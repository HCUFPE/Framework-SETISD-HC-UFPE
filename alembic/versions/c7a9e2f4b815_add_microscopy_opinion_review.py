"""Revisão do parecer preliminar: revisor, data da revisão e motivo da devolução.

Revision ID: c7a9e2f4b815
Revises: b3f1d7e9a240
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "c7a9e2f4b815"
down_revision: Union[str, Sequence[str], None] = "b3f1d7e9a240"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Acrescenta as colunas anuláveis da revisão; linhas existentes (laudos da macro) ficam nulas."""
    with op.batch_alter_table("ap_registros_diagnostico") as batch:
        batch.add_column(sa.Column("revisado_por", sa.Text(), nullable=True))
        batch.add_column(sa.Column("revisado_em", sa.String(length=40), nullable=True))
        batch.add_column(sa.Column("motivo_devolucao", sa.Text(), nullable=True))


def downgrade() -> None:
    """Remove as colunas da revisão do parecer."""
    with op.batch_alter_table("ap_registros_diagnostico") as batch:
        batch.drop_column("motivo_devolucao")
        batch.drop_column("revisado_em")
        batch.drop_column("revisado_por")
