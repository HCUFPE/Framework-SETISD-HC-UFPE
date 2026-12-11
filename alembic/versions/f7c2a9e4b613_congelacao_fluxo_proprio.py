"""Congelação com fluxo próprio (RF024, UC014)

Revision ID: f7c2a9e4b613
Revises: e5b9d3a7c214
Create Date: 2026-12-09 14:00:00.000000

Cria `congelacoes` (aba "Congela": residente, patologista, lâminas, laudo e marcação do AGHU).
Os CO já recebidos ganham a sua linha, e os que ainda estavam na Recepção passam para a fila
da Congelação.
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f7c2a9e4b613'
down_revision: Union[str, Sequence[str], None] = 'e5b9d3a7c214'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria `congelacoes` e leva os CO já recebidos para a fila da Congelação."""
    conexao = op.get_bind()
    # O startup roda create_all: a tabela pode já existir, vazia, antes da migração.
    if not sa.inspect(conexao).has_table('congelacoes'):
        _criar_tabela()
    agora = datetime.now(timezone.utc).replace(tzinfo=None)
    conexao.execute(
        sa.text(
            "INSERT INTO congelacoes (exame_id, laudo_copiado_aghu, created_at) "
            "SELECT id, 0, :agora FROM exames WHERE tipo = 'CO' AND deleted_at IS NULL "
            "AND id NOT IN (SELECT exame_id FROM congelacoes)"
        ),
        {"agora": agora},
    )
    conexao.execute(
        sa.text(
            "UPDATE exames SET etapa_atual = 'CONGELACAO' "
            "WHERE tipo = 'CO' AND etapa_atual = 'RECEPCAO' AND deleted_at IS NULL"
        )
    )


def _criar_tabela() -> None:
    """Cria a tabela `congelacoes`, igual ao modelo."""
    op.create_table(
        'congelacoes',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('exame_id', sa.Integer(), sa.ForeignKey('exames.id'), nullable=False),
        sa.Column('residente_id', sa.String(), nullable=True),
        sa.Column('patologista_id', sa.String(), nullable=True),
        sa.Column('qtde_laminas', sa.Integer(), nullable=True),
        sa.Column('laudo_texto', sa.Text(), nullable=True),
        sa.Column('laudo_copiado_aghu', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('laudo_copiado_por', sa.String(), nullable=True),
        sa.Column('laudo_copiado_em', sa.DateTime(), nullable=True),
        sa.Column('concluido_em', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('exame_id', name='uq_congelacao_exame'),
        sa.CheckConstraint('qtde_laminas IS NULL OR qtde_laminas >= 1', name='ck_congelacao_qtde_laminas'),
    )


def downgrade() -> None:
    """Remove `congelacoes` e devolve à Recepção os CO que estavam na fila da Congelação."""
    op.execute("UPDATE exames SET etapa_atual = 'RECEPCAO' WHERE tipo = 'CO' AND etapa_atual = 'CONGELACAO'")
    op.drop_table('congelacoes')
