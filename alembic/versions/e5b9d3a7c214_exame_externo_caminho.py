"""Exame externo: caminho escolhido na conferência (RF006, RF022)

Revision ID: e5b9d3a7c214
Revises: c4a8e2f1d907
Create Date: 2026-12-09 10:00:00.000000

O externo chega pela regulação e aparece na lista com origem Paciente Externo. Na conferência,
a Recepção escolhe o caminho (FRASCO, REVISAO ou IHQ_EXTERNA) e marca as etapas feitas fora.
Acrescenta em `exames`: `externo`, `caminho_externo`, `etapa_inicial`,
`etapas_realizadas_fora`, `referencia_externa` e `numero_cmce`.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e5b9d3a7c214'
down_revision: Union[str, Sequence[str], None] = 'c4a8e2f1d907'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Acrescenta as colunas do exame externo em `exames`."""
    with op.batch_alter_table('exames') as batch_op:
        batch_op.add_column(sa.Column('externo', sa.Boolean(), nullable=False, server_default=sa.text('0')))
        batch_op.add_column(sa.Column('caminho_externo', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('etapa_inicial', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('etapas_realizadas_fora', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('referencia_externa', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('numero_cmce', sa.String(), nullable=True))


def downgrade() -> None:
    """Remove as colunas do exame externo."""
    with op.batch_alter_table('exames') as batch_op:
        batch_op.drop_column('numero_cmce')
        batch_op.drop_column('referencia_externa')
        batch_op.drop_column('etapas_realizadas_fora')
        batch_op.drop_column('etapa_inicial')
        batch_op.drop_column('caminho_externo')
        batch_op.drop_column('externo')
