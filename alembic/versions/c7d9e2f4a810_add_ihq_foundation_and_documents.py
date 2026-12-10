"""Add IHQ execution foundation tables, generic documents, and promoted columns."""

import json
from typing import Any, Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7d9e2f4a810"
down_revision: Union[str, Sequence[str], None] = "b3f1d7e9a240"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _extrair_colunas_payload(payload_bruto: str) -> dict[str, Any]:
    """Lê apenas campos já existentes no JSON de `ap_exames_ihq`, sem inventar dados."""
    payload = json.loads(payload_bruto) if payload_bruto else {}
    status = str(payload.get("status") or "SOLICITADA").strip() or "SOLICITADA"
    concluida_em = payload.get("concluidaTecnicamenteEm") or payload.get("concluida_tecnicamente_em")
    if "observacaoTecnica" in payload and payload.get("observacaoTecnica") is not None:
        observacao_tecnica = payload.get("observacaoTecnica")
    elif "observacao_tecnica" in payload and payload.get("observacao_tecnica") is not None:
        observacao_tecnica = payload.get("observacao_tecnica")
    else:
        observacao_tecnica = payload.get("resultadoTecnico") or payload.get("resultado_tecnico")
    solicitacao_complementar_id = (
        payload.get("solicitacaoComplementarId")
        if payload.get("solicitacaoComplementarId") is not None
        else payload.get("solicitacao_complementar_id")
    )
    return {
        "status": status,
        "concluida_tecnicamente_em": concluida_em,
        "observacao_tecnica": observacao_tecnica,
        "solicitacao_complementar_id": solicitacao_complementar_id,
    }


def backfill_exames_ihq(conexao: sa.engine.Connection) -> int:
    """Copia `status`, `concluidaTecnicamenteEm` e `resultadoTecnico` -> `observacao_tecnica`."""
    linhas = conexao.execute(
        sa.text("SELECT codigo_interno, payload FROM ap_exames_ihq")
    ).all()
    atualizados = 0
    for codigo_interno, payload_bruto in linhas:
        valores = _extrair_colunas_payload(payload_bruto)
        conexao.execute(
            sa.text(
                "UPDATE ap_exames_ihq "
                "SET status = :status, "
                "    concluida_tecnicamente_em = :concluida_tecnicamente_em, "
                "    observacao_tecnica = :observacao_tecnica, "
                "    solicitacao_complementar_id = :solicitacao_complementar_id "
                "WHERE codigo_interno = :codigo_interno"
            ),
            {"codigo_interno": codigo_interno, **valores},
        )
        atualizados += 1
    return atualizados


def upgrade() -> None:
    """Cria tabelas de IHQ e documentos e promove colunas de `ap_exames_ihq` e `ap_casos_etapa`."""
    op.create_table(
        "ap_anticorpos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("nome", sa.String(length=80), nullable=False, unique=True),
        sa.Column("sigla", sa.String(length=40), nullable=True),
        sa.Column("descricao", sa.Text(), nullable=True),
        sa.Column("disponivel_internamente_padrao", sa.Boolean(), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column("criado_por", sa.Text(), nullable=False),
        sa.Column("criado_em", sa.String(length=40), nullable=False),
        sa.Column("atualizado_por", sa.Text(), nullable=False),
        sa.Column("atualizado_em", sa.String(length=40), nullable=False),
    )

    op.create_table(
        "ap_laboratorios_externos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("nome", sa.String(length=160), nullable=False, unique=True),
        sa.Column("tipo_servico", sa.String(length=40), nullable=True),
        sa.Column("contato", sa.String(length=160), nullable=True),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column("criado_por", sa.Text(), nullable=False),
        sa.Column("criado_em", sa.String(length=40), nullable=False),
        sa.Column("atualizado_por", sa.Text(), nullable=False),
        sa.Column("atualizado_em", sa.String(length=40), nullable=False),
    )

    op.create_table(
        "ap_rodadas_ihq",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "codigo_interno_ihq",
            sa.String(length=40),
            sa.ForeignKey("ap_exames_ihq.codigo_interno"),
            nullable=False,
        ),
        sa.Column("numero_rodada", sa.Integer(), nullable=False),
        sa.Column("via_execucao", sa.String(length=20), nullable=False),
        sa.Column(
            "laboratorio_externo_id",
            sa.Integer(),
            sa.ForeignKey("ap_laboratorios_externos.id"),
            nullable=True,
        ),
        sa.Column("blocos_selecionados", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("responsavel", sa.Text(), nullable=True),
        sa.Column("iniciada_em", sa.String(length=40), nullable=True),
        sa.Column("enviada_em", sa.String(length=40), nullable=True),
        sa.Column("recebida_em", sa.String(length=40), nullable=True),
        sa.Column("concluida_em", sa.String(length=40), nullable=True),
        sa.Column("observacao", sa.Text(), nullable=True),
        sa.Column("criado_em", sa.String(length=40), nullable=False),
        sa.Column("atualizado_em", sa.String(length=40), nullable=False),
        sa.UniqueConstraint(
            "codigo_interno_ihq", "numero_rodada", name="uq_ap_rodadas_ihq_exame_numero"
        ),
    )
    op.create_index(
        "ix_ap_rodadas_ihq_codigo_interno_ihq", "ap_rodadas_ihq", ["codigo_interno_ihq"]
    )
    op.create_index("ix_ap_rodadas_ihq_status", "ap_rodadas_ihq", ["status"])

    op.create_table(
        "ap_rodadas_ihq_anticorpos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "rodada_ihq_id",
            sa.Integer(),
            sa.ForeignKey("ap_rodadas_ihq.id"),
            nullable=False,
        ),
        sa.Column(
            "anticorpo_id",
            sa.Integer(),
            sa.ForeignKey("ap_anticorpos.id"),
            nullable=False,
        ),
        sa.Column("disponibilidade_verificada", sa.String(length=20), nullable=False),
        sa.Column("observacao_tecnica", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("removido_em", sa.String(length=40), nullable=True),
    )
    op.create_index(
        "ix_ap_rodadas_ihq_anticorpos_rodada_ihq_id",
        "ap_rodadas_ihq_anticorpos",
        ["rodada_ihq_id"],
    )
    op.create_index(
        "ix_ap_rodadas_ihq_anticorpos_anticorpo_id",
        "ap_rodadas_ihq_anticorpos",
        ["anticorpo_id"],
    )

    with op.batch_alter_table("ap_exames_ihq") as batch_op:
        batch_op.add_column(sa.Column("solicitacao_complementar_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "status", sa.String(length=30), nullable=False, server_default="SOLICITADA"
            )
        )
        batch_op.add_column(
            sa.Column("concluida_tecnicamente_em", sa.String(length=40), nullable=True)
        )
        batch_op.add_column(sa.Column("observacao_tecnica", sa.Text(), nullable=True))
        batch_op.create_index("ix_ap_exames_ihq_status", ["status"])

    with op.batch_alter_table("ap_casos_etapa") as batch_op:
        batch_op.add_column(sa.Column("codigo_interno_ihq", sa.String(length=40), nullable=True))
        batch_op.create_foreign_key(
            "fk_ap_casos_etapa_codigo_interno_ihq",
            "ap_exames_ihq",
            ["codigo_interno_ihq"],
            ["codigo_interno"],
        )
        batch_op.create_index("ix_ap_casos_etapa_codigo_interno_ihq", ["codigo_interno_ihq"])

    op.create_table(
        "ap_documentos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "caso_numero",
            sa.String(length=40),
            sa.ForeignKey("ap_casos.numero_interno"),
            nullable=False,
        ),
        sa.Column("solicitacao_complementar_id", sa.Integer(), nullable=True),
        sa.Column(
            "rodada_ihq_id",
            sa.Integer(),
            sa.ForeignKey("ap_rodadas_ihq.id"),
            nullable=True,
        ),
        sa.Column(
            "caso_etapa_id",
            sa.Integer(),
            sa.ForeignKey("ap_casos_etapa.id"),
            nullable=True,
        ),
        sa.Column("tipo_documento", sa.String(length=40), nullable=False),
        sa.Column("nome_arquivo", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False, unique=True),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("tamanho_bytes", sa.Integer(), nullable=True),
        sa.Column("hash_sha256", sa.String(length=64), nullable=True),
        sa.Column("enviado_por", sa.Text(), nullable=False),
        sa.Column("enviado_em", sa.String(length=40), nullable=False),
        sa.Column("removido_em", sa.String(length=40), nullable=True),
    )
    op.create_index("ix_ap_documentos_caso_numero", "ap_documentos", ["caso_numero"])
    op.create_index("ix_ap_documentos_rodada_ihq_id", "ap_documentos", ["rodada_ihq_id"])
    op.create_index("ix_ap_documentos_caso_etapa_id", "ap_documentos", ["caso_etapa_id"])

    backfill_exames_ihq(op.get_bind())


def downgrade() -> None:
    """Reverte as tabelas de documentos e IHQ e remove colunas promovidas."""
    op.drop_index("ix_ap_documentos_caso_etapa_id", table_name="ap_documentos")
    op.drop_index("ix_ap_documentos_rodada_ihq_id", table_name="ap_documentos")
    op.drop_index("ix_ap_documentos_caso_numero", table_name="ap_documentos")
    op.drop_table("ap_documentos")

    with op.batch_alter_table("ap_casos_etapa") as batch_op:
        batch_op.drop_index("ix_ap_casos_etapa_codigo_interno_ihq")
        batch_op.drop_constraint("fk_ap_casos_etapa_codigo_interno_ihq", type_="foreignkey")
        batch_op.drop_column("codigo_interno_ihq")

    with op.batch_alter_table("ap_exames_ihq") as batch_op:
        batch_op.drop_index("ix_ap_exames_ihq_status")
        batch_op.drop_column("observacao_tecnica")
        batch_op.drop_column("concluida_tecnicamente_em")
        batch_op.drop_column("status")
        batch_op.drop_column("solicitacao_complementar_id")

    op.drop_index(
        "ix_ap_rodadas_ihq_anticorpos_anticorpo_id",
        table_name="ap_rodadas_ihq_anticorpos",
    )
    op.drop_index(
        "ix_ap_rodadas_ihq_anticorpos_rodada_ihq_id",
        table_name="ap_rodadas_ihq_anticorpos",
    )
    op.drop_table("ap_rodadas_ihq_anticorpos")

    op.drop_index("ix_ap_rodadas_ihq_status", table_name="ap_rodadas_ihq")
    op.drop_index("ix_ap_rodadas_ihq_codigo_interno_ihq", table_name="ap_rodadas_ihq")
    op.drop_table("ap_rodadas_ihq")

    op.drop_table("ap_laboratorios_externos")
    op.drop_table("ap_anticorpos")
