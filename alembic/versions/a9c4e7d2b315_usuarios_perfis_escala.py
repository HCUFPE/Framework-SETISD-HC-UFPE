"""usuarios, usuarios_perfis e escala de plantão da congelação (RF002, RF020)

Revision ID: a9c4e7d2b315
Revises: f7c2a9e4b613
Create Date: 2026-12-10 18:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a9c4e7d2b315"
down_revision: Union[str, None] = "f7c2a9e4b613"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria as tabelas do RBAC local e da escala de plantão."""
    op.create_table(
        "usuarios",
        sa.Column("login", sa.String(), primary_key=True),
        sa.Column("nome", sa.String(), nullable=False),
        sa.Column("matricula", sa.String(), nullable=True),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("lotacao", sa.String(), nullable=True),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("ultimo_acesso_em", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "usuarios_perfis",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("login", sa.String(), sa.ForeignKey("usuarios.login"), nullable=False),
        sa.Column("perfil", sa.String(), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("registrado_por", sa.String(), nullable=False),
        sa.Column("registrado_em", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_usuarios_perfis_login", "usuarios_perfis", ["login"])
    op.create_index(
        "uq_usuario_perfil_ativo",
        "usuarios_perfis",
        ["login"],
        unique=True,
        sqlite_where=sa.text("ativo = 1"),
    )
    op.create_table(
        "escalas_plantao_congelacao",
        sa.Column("dia", sa.Date(), primary_key=True),
        sa.Column("residente_login", sa.String(), sa.ForeignKey("usuarios.login"), nullable=False),
        sa.Column("registrado_por", sa.String(), nullable=False),
        sa.Column("registrado_em", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    """Remove as tabelas do RBAC local e da escala."""
    op.drop_table("escalas_plantao_congelacao")
    op.drop_index("uq_usuario_perfil_ativo", table_name="usuarios_perfis")
    op.drop_index("ix_usuarios_perfis_login", table_name="usuarios_perfis")
    op.drop_table("usuarios_perfis")
    op.drop_table("usuarios")
