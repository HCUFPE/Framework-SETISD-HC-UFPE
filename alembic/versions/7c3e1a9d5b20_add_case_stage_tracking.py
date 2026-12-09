"""Add case stage occurrences (caso_etapa) with idempotent backfill."""

import json
from datetime import datetime, timezone
from typing import Any, Sequence, Union

from alembic import op
import sqlalchemy as sa

from src.helpers.caso_etapa_helper import etapas_para_backfill


revision: str = "7c3e1a9d5b20"
down_revision: Union[str, Sequence[str], None] = "f24b8f67c2d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json(valor: Any) -> str | None:
    """Serializa responsáveis sem alterar acentuação."""
    return json.dumps(valor, ensure_ascii=False) if valor else None


def upgrade() -> None:
    """Cria a tabela e copia as etapas já existentes, sem duplicar em reexecução."""
    op.create_table(
        "ap_casos_etapa",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("caso_numero", sa.String(length=40), sa.ForeignKey("ap_casos.numero_interno"), nullable=False),
        sa.Column("etapa", sa.String(length=30), nullable=False),
        sa.Column("sequencia", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("origem_execucao", sa.String(length=20), nullable=False),
        sa.Column("iniciada_em", sa.String(length=40), nullable=True),
        sa.Column("concluida_em", sa.String(length=40), nullable=True),
        sa.Column("responsavel_inicio", sa.Text(), nullable=True),
        sa.Column("responsavel_fim", sa.Text(), nullable=True),
        sa.Column("observacao", sa.Text(), nullable=True),
        sa.Column("criado_em", sa.String(length=40), nullable=False),
        sa.UniqueConstraint("caso_numero", "sequencia", name="uq_ap_casos_etapa_caso_sequencia"),
    )
    op.create_index("ix_ap_casos_etapa_caso_numero", "ap_casos_etapa", ["caso_numero"])
    op.create_index("ix_ap_casos_etapa_etapa_status", "ap_casos_etapa", ["etapa", "status"])
    backfill(op.get_bind())


def backfill(conexao: sa.engine.Connection) -> int:
    """Insere ocorrências para casos que ainda não as têm; retorna quantas foram criadas."""
    agora = datetime.now(timezone.utc).isoformat()
    ja_migrados = {
        linha[0] for linha in conexao.execute(sa.text("SELECT DISTINCT caso_numero FROM ap_casos_etapa"))
    }
    criadas = 0
    for numero, status_caso, payload_bruto in conexao.execute(
        sa.text("SELECT numero_interno, status, payload FROM ap_casos")
    ).all():
        if numero in ja_migrados:
            continue
        payload = json.loads(payload_bruto)
        etapas = etapas_para_backfill(payload, status_caso)
        for etapa in etapas:
            conexao.execute(
                sa.text(
                    "INSERT INTO ap_casos_etapa (caso_numero, etapa, sequencia, status, origem_execucao, "
                    "iniciada_em, concluida_em, responsavel_inicio, responsavel_fim, observacao, criado_em) "
                    "VALUES (:caso, :etapa, :sequencia, :status, :origem, :iniciada, :concluida, "
                    ":resp_inicio, :resp_fim, :observacao, :criado)"
                ),
                {
                    "caso": numero,
                    "etapa": etapa["etapa"],
                    "sequencia": etapa["sequencia"],
                    "status": etapa["status"],
                    "origem": "EXTERNA" if etapa["status"] == "CONCLUIDA_EXTERNAMENTE" else "INTERNA",
                    "iniciada": etapa.get("iniciadaEm"),
                    "concluida": etapa.get("concluidaEm"),
                    "resp_inicio": _json(etapa.get("responsavelInicio")),
                    "resp_fim": _json(etapa.get("responsavelFim")),
                    "observacao": etapa.get("observacao"),
                    "criado": agora,
                },
            )
            criadas += 1
    return criadas


def downgrade() -> None:
    """Remove a tabela; `etapaAtual` continua no payload do caso, sem perda operacional."""
    op.drop_index("ix_ap_casos_etapa_etapa_status", table_name="ap_casos_etapa")
    op.drop_index("ix_ap_casos_etapa_caso_numero", table_name="ap_casos_etapa")
    op.drop_table("ap_casos_etapa")
