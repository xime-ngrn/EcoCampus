"""Restaura los índices de consulta de db/schema.sql (RNF7)

La migración inicial (4ed7d134b80f) se generó cuando los modelos no declaraban estos índices,
así que los eliminó de la base. Ahora están en los modelos y esta migración los vuelve a crear.

Revision ID: 9b2f6c1d7e40
Revises: 4ed7d134b80f
Create Date: 2026-12-02 12:00:00

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '9b2f6c1d7e40'
down_revision = '4ed7d134b80f'
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        'idx_registro_periodo_recurso',
        'registro_ambiental',
        ['id_periodo', 'id_recurso'],
        unique=False,
        if_not_exists=True,
    )
    op.create_index('idx_huella_periodo', 'huella_carbono', ['id_periodo'], unique=False, if_not_exists=True)


def downgrade():
    op.drop_index('idx_huella_periodo', table_name='huella_carbono', if_exists=True)
    op.drop_index('idx_registro_periodo_recurso', table_name='registro_ambiental', if_exists=True)
