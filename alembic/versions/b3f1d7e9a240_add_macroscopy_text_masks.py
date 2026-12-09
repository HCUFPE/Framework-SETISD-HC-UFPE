"""Add mascara_texto (máscaras de texto da macroscopia, com lacunas)."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b3f1d7e9a240"
down_revision: Union[str, Sequence[str], None] = "a6e8c4d2b710"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria a tabela vazia: as máscaras iniciais só entram com os textos fornecidos pelo SAP."""
    op.create_table(
        "ap_mascaras_texto",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("tipo_material", sa.String(length=120), nullable=False),
        sa.Column("etapa", sa.String(length=30), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column("criado_por", sa.Text(), nullable=False),
        sa.Column("criado_em", sa.String(length=40), nullable=False),
        sa.Column("atualizado_por", sa.Text(), nullable=False),
        sa.Column("atualizado_em", sa.String(length=40), nullable=False),
    )
    op.create_index("ix_ap_mascaras_texto_tipo_material", "ap_mascaras_texto", ["tipo_material"])


def downgrade() -> None:
    """Remove a tabela de máscaras; os registros guardam só o texto aplicado e a referência."""
    op.drop_index("ix_ap_mascaras_texto_tipo_material", table_name="ap_mascaras_texto")
    op.drop_table("ap_mascaras_texto")
