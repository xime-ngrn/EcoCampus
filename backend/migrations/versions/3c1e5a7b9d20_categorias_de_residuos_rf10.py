"""Categorías de residuos para RF10 (orgánicos, reciclables, no reciclables, manejo especial, peligrosos)

Agrega una fila de cat_recurso_residuo por categoría, con su clasificación en categoria_circular y
su rango esperado (RF6/RF12). Si la categoría aún no tiene factor de emisión, copia el factor del
recurso genérico RESIDUO (SEMARNAT / relleno sanitario) para que RF14 calcule su huella; el
administrador puede cambiarlo en «Factores de emisión». No toca datos que ya existan.

Revision ID: 3c1e5a7b9d20
Revises: 9b2f6c1d7e40
Create Date: 2026-12-06 16:30:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '3c1e5a7b9d20'
down_revision = '9b2f6c1d7e40'
branch_labels = None
depends_on = None

# nombre, categoria_circular (clasificación), rango_min, rango_max (kg). Igual que seed.py.
CATEGORIAS = [
    ('RESIDUO_ORGANICO', 'APROVECHABLE', 1, 10000),
    ('RESIDUO_INORGANICO_RECICLABLE', 'APROVECHABLE', 1, 10000),
    ('RESIDUO_INORGANICO_NO_RECICLABLE', 'NO_APROVECHABLE', 1, 10000),
    ('RESIDUO_MANEJO_ESPECIAL', 'MANEJO_ESPECIAL', 0.1, 2000),
    ('RESIDUO_PELIGROSO', 'PELIGROSO', 0.1, 500),
]


def upgrade():
    conexion = op.get_bind()

    for nombre, clasificacion, minimo, maximo in CATEGORIAS:
        existe = conexion.execute(
            sa.text('SELECT 1 FROM cat_recurso_residuo WHERE nombre = :n'), {'n': nombre}
        ).first()
        if existe is None:
            conexion.execute(
                sa.text(
                    'INSERT INTO cat_recurso_residuo (nombre, categoria_circular, unidad_medida, '
                    'rango_min, rango_max) VALUES (:n, :c, :u, :a, :b)'
                ),
                {'n': nombre, 'c': clasificacion, 'u': 'kg', 'a': minimo, 'b': maximo},
            )

    # Factor del recurso genérico RESIDUO (el vigente más reciente), si lo hay
    factor = conexion.execute(
        sa.text(
            'SELECT f.valor_factor, f.unidad_factor, f.alcance, f.fuente_oficial, f.fecha_vigencia '
            'FROM factor_emision_conversion f '
            'JOIN cat_recurso_residuo r ON r.id_recurso = f.id_recurso '
            "WHERE r.nombre = 'RESIDUO' AND f.es_vigente "
            'ORDER BY f.fecha_vigencia DESC, f.id_factor DESC'
        )
    ).first()
    if factor is None:
        return

    for nombre, *_ in CATEGORIAS:
        id_recurso = conexion.execute(
            sa.text('SELECT id_recurso FROM cat_recurso_residuo WHERE nombre = :n'), {'n': nombre}
        ).scalar()
        tiene_factor = conexion.execute(
            sa.text('SELECT 1 FROM factor_emision_conversion WHERE id_recurso = :r'), {'r': id_recurso}
        ).first()
        if tiene_factor is None:
            conexion.execute(
                sa.text(
                    'INSERT INTO factor_emision_conversion (id_recurso, valor_factor, unidad_factor, '
                    'alcance, fuente_oficial, fecha_vigencia, es_vigente) '
                    'VALUES (:r, :v, :u, :a, :f, :d, :e)'
                ),
                {
                    'r': id_recurso,
                    'v': factor.valor_factor,
                    'u': factor.unidad_factor,
                    'a': factor.alcance,
                    'f': factor.fuente_oficial,
                    'd': factor.fecha_vigencia,
                    'e': True,
                },
            )


def downgrade():
    # Solo quita las categorías que ningún registro usa (con registros, hay que corregirlos antes)
    conexion = op.get_bind()
    for nombre, *_ in CATEGORIAS:
        id_recurso = conexion.execute(
            sa.text('SELECT id_recurso FROM cat_recurso_residuo WHERE nombre = :n'), {'n': nombre}
        ).scalar()
        if id_recurso is None:
            continue
        en_uso = conexion.execute(
            sa.text('SELECT 1 FROM registro_ambiental WHERE id_recurso = :r'), {'r': id_recurso}
        ).first()
        if en_uso is None:
            conexion.execute(
                sa.text('DELETE FROM factor_emision_conversion WHERE id_recurso = :r'), {'r': id_recurso}
            )
            conexion.execute(
                sa.text('DELETE FROM cat_recurso_residuo WHERE id_recurso = :r'), {'r': id_recurso}
            )
