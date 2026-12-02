from datetime import datetime, timezone
from app.extensions import db


class PeriodoRegistro(db.Model):
    __tablename__ = "periodo_registro"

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

    __table_args__ = (db.CheckConstraint("fecha_inicio < fecha_fin", name="chk_fechas_periodo"),)


class AreaEdificio(db.Model):
    __tablename__ = "area_edificio"

    id_area = db.Column(db.Integer, primary_key=True)
    nombre_area = db.Column(db.String(80), unique=True, nullable=False)
    tipo_espacio = db.Column(db.String(40), nullable=False)


class CatRecursoResiduo(db.Model):
    __tablename__ = "cat_recurso_residuo"

    id_recurso = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), unique=True, nullable=False)
    categoria_circular = db.Column(db.String(40), nullable=True)
    unidad_medida = db.Column(db.String(15), nullable=False)
    rango_min = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    rango_max = db.Column(db.Numeric(10, 2), nullable=False)


class FactorEmisionConversion(db.Model):
    __tablename__ = "factor_emision_conversion"

    id_factor = db.Column(db.Integer, primary_key=True)
    id_recurso = db.Column(db.Integer, db.ForeignKey("cat_recurso_residuo.id_recurso"), nullable=False)
    valor_factor = db.Column(db.Numeric(12, 6), nullable=False)
    unidad_factor = db.Column(db.String(25), nullable=False)
    alcance = db.Column(db.String(15), nullable=False)
    fuente_oficial = db.Column(db.String(120), nullable=False)
    fecha_vigencia = db.Column(db.Date, nullable=False)
    vigente_hasta = db.Column(db.Date, nullable=True)
    es_vigente = db.Column(db.Boolean, nullable=False, default=True)
    parametros_proxy = db.Column(db.Text, nullable=True)


class RegistroAmbiental(db.Model):
    __tablename__ = "registro_ambiental"

    id_registro = db.Column(db.Integer, primary_key=True)
    folio = db.Column(db.String(20), unique=True, nullable=True)
    id_periodo = db.Column(db.Integer, db.ForeignKey("periodo_registro.id_periodo"), nullable=False)
    id_recurso = db.Column(db.Integer, db.ForeignKey("cat_recurso_residuo.id_recurso"), nullable=False)
    id_area = db.Column(db.Integer, db.ForeignKey("area_edificio.id_area"), nullable=False)
    id_usuario_capturista = db.Column(db.Integer, db.ForeignKey("usuario.id_usuario"), nullable=False)
    tipo_ingreso = db.Column(db.String(25), nullable=False)
    cantidad = db.Column(db.Numeric(12, 2), nullable=False)
    unidad_capturada = db.Column(db.String(15), nullable=False)
    destino_residuo = db.Column(db.String(40), nullable=True)
    variables_actividad_proxy = db.Column(db.Text, nullable=True)
    estado_registro = db.Column(db.String(20), nullable=False, default="VIGENTE")
    observaciones = db.Column(db.Text, nullable=True)
    fecha_registro = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    # Índice de db/schema.sql para las consultas por periodo y recurso (RNF7)
    __table_args__ = (db.Index("idx_registro_periodo_recurso", "id_periodo", "id_recurso"),)


class EvidenciaDocumental(db.Model):
    __tablename__ = "evidencia_documental"

    id_evidencia = db.Column(db.Integer, primary_key=True)
    id_registro = db.Column(db.Integer, db.ForeignKey("registro_ambiental.id_registro", ondelete="CASCADE"), nullable=False)
    nombre_archivo = db.Column(db.String(150), nullable=False)
    formato_archivo = db.Column(db.String(5), nullable=False)
    tamano_mb = db.Column(db.Numeric(4, 2), nullable=False)
    ruta_almacenamiento = db.Column(db.String(255), nullable=False)
    metadatos = db.Column(db.Text, nullable=True)
    fecha_carga = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class HuellaCarbono(db.Model):
    __tablename__ = "huella_carbono"

    id_huella = db.Column(db.Integer, primary_key=True)
    id_registro = db.Column(db.Integer, db.ForeignKey("registro_ambiental.id_registro", ondelete="CASCADE"), unique=True, nullable=False)
    id_periodo = db.Column(db.Integer, db.ForeignKey("periodo_registro.id_periodo"), nullable=False)
    id_factor = db.Column(db.Integer, db.ForeignKey("factor_emision_conversion.id_factor"), nullable=False)
    emision_kg_co2e = db.Column(db.Numeric(14, 4), nullable=False)
    fecha_calculo = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    # Índice de db/schema.sql para sumar la huella por periodo (RNF7)
    __table_args__ = (db.Index("idx_huella_periodo", "id_periodo"),)


class MetaReduccion(db.Model):
    __tablename__ = "meta_reduccion"

    id_meta = db.Column(db.Integer, primary_key=True)
    id_recurso = db.Column(db.Integer, db.ForeignKey("cat_recurso_residuo.id_recurso"), nullable=False)
    id_area = db.Column(db.Integer, db.ForeignKey("area_edificio.id_area"), nullable=True)
    id_periodo_base = db.Column(db.Integer, db.ForeignKey("periodo_registro.id_periodo"), nullable=False)
    id_periodo_objetivo = db.Column(db.Integer, db.ForeignKey("periodo_registro.id_periodo"), nullable=False)
    id_usuario_directivo = db.Column(db.Integer, db.ForeignKey("usuario.id_usuario"), nullable=False)
    porcentaje_reduccion = db.Column(db.Numeric(5, 2), nullable=False)
    valor_base = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    valor_objetivo = db.Column(db.Numeric(12, 2), nullable=False)
    porcentaje_avance = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    color_semaforo = db.Column(db.String(10), nullable=False, default="ROJO")
    estado_meta = db.Column(db.String(15), nullable=False, default="ACTIVA")


class CatRecomendacion(db.Model):
    __tablename__ = "cat_recomendacion"

    id_recomendacion = db.Column(db.Integer, primary_key=True)
    id_recurso = db.Column(db.Integer, db.ForeignKey("cat_recurso_residuo.id_recurso"), nullable=False)
    titulo = db.Column(db.String(100), nullable=False)
    descripcion_recomendacion = db.Column(db.Text, nullable=False)
    criterio_prioridad = db.Column(db.String(30), nullable=False)
