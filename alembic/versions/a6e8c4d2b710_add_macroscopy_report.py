"""Add registro_diagnostico (laudo macroscópico versionado) com a versão 1 dos registros concluídos."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a6e8c4d2b710"
down_revision: Union[str, Sequence[str], None] = "9d4b2f6a1c30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria a tabela e grava uma versão por registro concluído; só a última de cada caso fica vigente."""
    op.create_table(
        "ap_registros_diagnostico",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("caso_numero", sa.String(length=40), sa.ForeignKey("ap_casos.numero_interno"), nullable=False),
        sa.Column("tipo", sa.String(length=40), nullable=False),
        sa.Column("caso_etapa_id", sa.Integer(), sa.ForeignKey("ap_casos_etapa.id"), nullable=True),
        sa.Column("registro_macroscopia_id", sa.Integer(), sa.ForeignKey("ap_registros_macroscopia.id"), nullable=True),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("versao_anterior_id", sa.Integer(), sa.ForeignKey("ap_registros_diagnostico.id"), nullable=True),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("autor", sa.Text(), nullable=False),
        sa.Column("registrado_em", sa.String(length=40), nullable=False),
        sa.Column("motivo_correcao", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.UniqueConstraint("caso_numero", "tipo", "versao", name="uq_ap_registros_diagnostico_versao"),
    )
    op.create_index("ix_ap_registros_diagnostico_caso_numero", "ap_registros_diagnostico", ["caso_numero"])

    conexao = op.get_bind()
    concluidos = conexao.execute(sa.text(
        "SELECT id, caso_numero, caso_etapa_id, descricao_macroscopica, responsavel, registrado_em, atualizado_em "
        "FROM ap_registros_macroscopia WHERE situacao = 'CONCLUIDO' ORDER BY caso_numero, id"
    )).fetchall()
    anterior: dict[str, tuple[int, int]] = {}
    for linha in concluidos:
        versao_anterior = anterior.get(linha.caso_numero)
        if versao_anterior:
            conexao.execute(sa.text("UPDATE ap_registros_diagnostico SET status = 'SUBSTITUIDO' WHERE id = :id"),
                            {"id": versao_anterior[0]})
        resultado = conexao.execute(sa.text(
            "INSERT INTO ap_registros_diagnostico (caso_numero, tipo, caso_etapa_id, registro_macroscopia_id, versao, "
            "versao_anterior_id, texto, autor, registrado_em, motivo_correcao, status) VALUES (:caso, 'LAUDO_MACROSCOPICO', "
            ":etapa, :registro, :versao, :anterior, :texto, :autor, :quando, :motivo, 'CONCLUIDO')"
        ), {
            "caso": linha.caso_numero, "etapa": linha.caso_etapa_id, "registro": linha.id,
            "versao": versao_anterior[1] + 1 if versao_anterior else 1,
            "anterior": versao_anterior[0] if versao_anterior else None,
            "texto": linha.descricao_macroscopica or "", "autor": linha.responsavel,
            "quando": linha.registrado_em or linha.atualizado_em,
            "motivo": "Nova macroscopia" if versao_anterior else None,
        })
        anterior[linha.caso_numero] = (resultado.lastrowid, versao_anterior[1] + 1 if versao_anterior else 1)


def downgrade() -> None:
    """Remove a tabela de laudos; o texto original continua em `ap_registros_macroscopia`."""
    op.drop_index("ix_ap_registros_diagnostico_caso_numero", table_name="ap_registros_diagnostico")
    op.drop_table("ap_registros_diagnostico")
