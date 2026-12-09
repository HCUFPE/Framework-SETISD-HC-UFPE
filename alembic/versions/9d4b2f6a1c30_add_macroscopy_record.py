"""Add macroscopy record (registro_macroscopia) with per-sample descriptions."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9d4b2f6a1c30"
down_revision: Union[str, Sequence[str], None] = "7c3e1a9d5b20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria a tabela de registros de macroscopia, vazia (não há dado legado a migrar)."""
    op.create_table(
        "ap_registros_macroscopia",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("caso_numero", sa.String(length=40), sa.ForeignKey("ap_casos.numero_interno"), nullable=False),
        sa.Column("caso_etapa_id", sa.Integer(), sa.ForeignKey("ap_casos_etapa.id"), nullable=False),
        sa.Column("situacao", sa.String(length=20), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("tipo_material", sa.String(length=120), nullable=True),
        sa.Column("descricoes_amostras", sa.Text(), nullable=False),
        sa.Column("descricao_macroscopica", sa.Text(), nullable=True),
        sa.Column("sobra_em_fixador", sa.Boolean(), nullable=True),
        sa.Column("peso_gramas", sa.Float(), nullable=True),
        sa.Column("medidas", sa.Text(), nullable=True),
        sa.Column("rota_processamento", sa.String(length=20), nullable=True),
        sa.Column("responsavel", sa.Text(), nullable=False),
        sa.Column("criado_em", sa.String(length=40), nullable=False),
        sa.Column("atualizado_em", sa.String(length=40), nullable=False),
        sa.Column("registrado_em", sa.String(length=40), nullable=True),
        sa.UniqueConstraint("caso_etapa_id"),
    )
    op.create_index("ix_ap_registros_macroscopia_caso_numero", "ap_registros_macroscopia", ["caso_numero"])
    op.create_index("ix_ap_registros_macroscopia_situacao", "ap_registros_macroscopia", ["situacao"])


def downgrade() -> None:
    """Remove a tabela de registros de macroscopia."""
    op.drop_index("ix_ap_registros_macroscopia_situacao", table_name="ap_registros_macroscopia")
    op.drop_index("ix_ap_registros_macroscopia_caso_numero", table_name="ap_registros_macroscopia")
    op.drop_table("ap_registros_macroscopia")
