"""Microscopia, laudos, complementos, IHQ, movimentações e retificações (RF010-RF023, UC017, UC018)

Revision ID: b1d5f8c3a902
Revises: a9c4e7d2b315
Create Date: 2026-12-10 19:00:00.000000

"""
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from src.models.microscopia_ihq import ANTICORPOS_INICIAIS, COLORACOES_INICIAIS

revision: str = "b1d5f8c3a902"
down_revision: Union[str, None] = "a9c4e7d2b315"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Adiciona colunas de liberação/arquivamento em `exames` e cria as tabelas de Microscopia e IHQ."""
    conexao = op.get_bind()
    inspetor = sa.inspect(conexao)
    agora = datetime.now(timezone.utc).replace(tzinfo=None)

    colunas_exames = {col["name"] for col in inspetor.get_columns("exames")}
    if "liberado_em" not in colunas_exames:
        op.add_column("exames", sa.Column("liberado_em", sa.DateTime(), nullable=True))
    if "arquivado_em" not in colunas_exames:
        op.add_column("exames", sa.Column("arquivado_em", sa.DateTime(), nullable=True))

    if not inspetor.has_table("coloracoes"):
        op.create_table(
            "coloracoes",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("sigla", sa.String(), nullable=False, unique=True),
            sa.Column("nome", sa.String(), nullable=False),
            sa.Column("especial", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
        )
        for dados in COLORACOES_INICIAIS:
            conexao.execute(
                sa.text(
                    "INSERT INTO coloracoes (sigla, nome, especial, ativo, created_at) "
                    "VALUES (:sigla, :nome, :especial, 1, :agora)"
                ),
                {**dados, "agora": agora},
            )

    if not inspetor.has_table("anticorpos"):
        op.create_table(
            "anticorpos",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("nome", sa.String(), nullable=False, unique=True),
            sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
        )
        for nome in ANTICORPOS_INICIAIS:
            conexao.execute(
                sa.text(
                    "INSERT INTO anticorpos (nome, ativo, created_at) VALUES (:nome, 1, :agora)"
                ),
                {"nome": nome, "agora": agora},
            )

    if not inspetor.has_table("laudos"):
        op.create_table(
            "laudos",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("exame_id", sa.Integer(), sa.ForeignKey("exames.id"), nullable=False),
            sa.Column("tipo", sa.String(), nullable=False),
            sa.Column("situacao", sa.String(), nullable=False),
            sa.Column("desfecho", sa.String(), nullable=True),
            sa.Column("texto", sa.Text(), nullable=True),
            sa.Column("microscopia_texto", sa.Text(), nullable=True),
            sa.Column("comentario_residente", sa.Text(), nullable=True),
            sa.Column("liberar_com_hp", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("residente", sa.String(), nullable=True),
            sa.Column("patologista", sa.String(), nullable=True),
            sa.Column("digitado_em", sa.DateTime(), nullable=True),
            sa.Column("pre_laudo_em", sa.DateTime(), nullable=True),
            sa.Column("aprovado_em", sa.DateTime(), nullable=True),
            sa.Column("laudo_copiado_aghu", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("laudo_copiado_por", sa.String(), nullable=True),
            sa.Column("laudo_copiado_em", sa.DateTime(), nullable=True),
            sa.Column("registrado_por", sa.String(), nullable=False),
            sa.Column("registrado_em", sa.DateTime(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_laudos_exame_id", "laudos", ["exame_id"])

    if not inspetor.has_table("pedidos_complemento"):
        op.create_table(
            "pedidos_complemento",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("exame_id", sa.Integer(), sa.ForeignKey("exames.id"), nullable=False),
            sa.Column("tipo", sa.String(), nullable=False),
            sa.Column("etapa_destino", sa.String(), nullable=True),
            sa.Column("cassete_id", sa.Integer(), sa.ForeignKey("cassetes.id"), nullable=True),
            sa.Column("coloracao_id", sa.Integer(), sa.ForeignKey("coloracoes.id"), nullable=True),
            sa.Column("instituicao_externa", sa.String(), nullable=True),
            sa.Column("descricao", sa.Text(), nullable=True),
            sa.Column("qtde_laminas_novas", sa.Integer(), nullable=True),
            sa.Column("situacao", sa.String(), nullable=False),
            sa.Column("exame_gerado_id", sa.Integer(), sa.ForeignKey("exames.id"), nullable=True),
            sa.Column("arquivo_pdf_nome", sa.String(), nullable=True),
            sa.Column("arquivo_pdf_caminho", sa.String(), nullable=True),
            sa.Column("data_laudo_externo", sa.String(), nullable=True),
            sa.Column("material_devolvido", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("registrado_por", sa.String(), nullable=False),
            sa.Column("registrado_em", sa.DateTime(), nullable=False),
            sa.Column("concluido_por", sa.String(), nullable=True),
            sa.Column("concluido_em", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
            sa.CheckConstraint(
                "qtde_laminas_novas IS NULL OR qtde_laminas_novas >= 0",
                name="ck_complemento_qtde_laminas",
            ),
        )
        op.create_index("ix_pedidos_complemento_exame_id", "pedidos_complemento", ["exame_id"])

    if not inspetor.has_table("rodadas_ihq"):
        op.create_table(
            "rodadas_ihq",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("exame_id", sa.Integer(), sa.ForeignKey("exames.id"), nullable=False),
            sa.Column("numero", sa.Integer(), nullable=False),
            sa.Column("pedido_complemento_id", sa.Integer(), sa.ForeignKey("pedidos_complemento.id"), nullable=True),
            sa.Column("situacao", sa.String(), nullable=False),
            sa.Column("tecnico_id", sa.String(), nullable=True),
            sa.Column("qtde_laminas", sa.Integer(), nullable=True),
            sa.Column("concluida_em", sa.DateTime(), nullable=True),
            sa.Column("registrado_por", sa.String(), nullable=False),
            sa.Column("registrado_em", sa.DateTime(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("exame_id", "numero", name="uq_rodada_ihq_exame_numero"),
            sa.CheckConstraint(
                "qtde_laminas IS NULL OR qtde_laminas >= 1",
                name="ck_rodada_ihq_qtde_laminas",
            ),
        )
        op.create_index("ix_rodadas_ihq_exame_id", "rodadas_ihq", ["exame_id"])

    if not inspetor.has_table("rodadas_ihq_blocos"):
        op.create_table(
            "rodadas_ihq_blocos",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("rodada_id", sa.Integer(), sa.ForeignKey("rodadas_ihq.id"), nullable=False),
            sa.Column("cassete_id", sa.Integer(), sa.ForeignKey("cassetes.id"), nullable=True),
            sa.Column("identificacao", sa.String(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_rodadas_ihq_blocos_rodada_id", "rodadas_ihq_blocos", ["rodada_id"])

    if not inspetor.has_table("rodadas_ihq_anticorpos"):
        op.create_table(
            "rodadas_ihq_anticorpos",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("rodada_id", sa.Integer(), sa.ForeignKey("rodadas_ihq.id"), nullable=False),
            sa.Column("anticorpo_id", sa.Integer(), sa.ForeignKey("anticorpos.id"), nullable=False),
            sa.Column("resultado", sa.Text(), nullable=True),
            sa.Column("percentual_celulas", sa.String(), nullable=True),
            sa.Column("intensidade", sa.String(), nullable=True),
            sa.Column("padrao", sa.String(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("rodada_id", "anticorpo_id", name="uq_rodada_anticorpo"),
        )
        op.create_index("ix_rodadas_ihq_anticorpos_rodada_id", "rodadas_ihq_anticorpos", ["rodada_id"])

    if not inspetor.has_table("movimentacoes"):
        op.create_table(
            "movimentacoes",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("exame_id", sa.Integer(), sa.ForeignKey("exames.id"), nullable=False),
            sa.Column("tipo", sa.String(), nullable=False),
            sa.Column("etapa_origem", sa.String(), nullable=False),
            sa.Column("etapa_destino", sa.String(), nullable=False),
            sa.Column("etapa_retorno", sa.String(), nullable=True),
            sa.Column("motivo", sa.Text(), nullable=True),
            sa.Column("registrado_por", sa.String(), nullable=False),
            sa.Column("registrado_em", sa.DateTime(), nullable=False),
            sa.Column("recebido_por", sa.String(), nullable=True),
            sa.Column("recebido_em", sa.DateTime(), nullable=True),
            sa.Column("observacao", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_movimentacoes_exame_id", "movimentacoes", ["exame_id"])

    if not inspetor.has_table("retificacoes"):
        op.create_table(
            "retificacoes",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("tabela", sa.String(), nullable=False),
            sa.Column("registro_id", sa.Integer(), nullable=False),
            sa.Column("justificativa", sa.Text(), nullable=False),
            sa.Column("audit_log_id", sa.Integer(), sa.ForeignKey("audit_logs.id"), nullable=True),
            sa.Column("registrado_por", sa.String(), nullable=False),
            sa.Column("registrado_em", sa.DateTime(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
        )


def downgrade() -> None:
    """Remove as tabelas criadas e as colunas adicionadas em `exames`."""
    op.drop_table("retificacoes")
    op.drop_index("ix_movimentacoes_exame_id", table_name="movimentacoes")
    op.drop_table("movimentacoes")
    op.drop_index("ix_rodadas_ihq_anticorpos_rodada_id", table_name="rodadas_ihq_anticorpos")
    op.drop_table("rodadas_ihq_anticorpos")
    op.drop_index("ix_rodadas_ihq_blocos_rodada_id", table_name="rodadas_ihq_blocos")
    op.drop_table("rodadas_ihq_blocos")
    op.drop_index("ix_rodadas_ihq_exame_id", table_name="rodadas_ihq")
    op.drop_table("rodadas_ihq")
    op.drop_index("ix_pedidos_complemento_exame_id", table_name="pedidos_complemento")
    op.drop_table("pedidos_complemento")
    op.drop_index("ix_laudos_exame_id", table_name="laudos")
    op.drop_table("laudos")
    op.drop_table("anticorpos")
    op.drop_table("coloracoes")
    op.drop_column("exames", "arquivado_em")
    op.drop_column("exames", "liberado_em")
