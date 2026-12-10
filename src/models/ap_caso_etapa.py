"""Registro das passagens de um caso pelas etapas do fluxo (`caso_etapa`, 04-modelo-dados.md)."""

from sqlalchemy import ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..resources.database import Base


STATUS_ETAPA = ("PENDENTE", "EM_ANDAMENTO", "CONCLUIDA", "CONCLUIDA_EXTERNAMENTE", "DISPENSADA")
ORIGENS_EXECUCAO = ("INTERNA", "EXTERNA")


class ApCasoEtapa(Base):
    """Ocorrência imutável em sequência: um retorno cria nova linha, nunca reaproveita a anterior."""

    __tablename__ = "ap_casos_etapa"
    __table_args__ = (
        UniqueConstraint("caso_numero", "sequencia", name="uq_ap_casos_etapa_caso_sequencia"),
        Index("ix_ap_casos_etapa_etapa_status", "etapa", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    caso_numero: Mapped[str] = mapped_column(
        ForeignKey("ap_casos.numero_interno"), nullable=False, index=True
    )
    codigo_interno_ihq: Mapped[str | None] = mapped_column(
        ForeignKey("ap_exames_ihq.codigo_interno", name="fk_ap_casos_etapa_codigo_interno_ihq"),
        nullable=True,
        index=True,
    )
    etapa: Mapped[str] = mapped_column(String(30), nullable=False)
    sequencia: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    origem_execucao: Mapped[str] = mapped_column(String(20), nullable=False, default="INTERNA")
    iniciada_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
    concluida_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Responsáveis no formato {"login", "nome"} já usado em todo o domínio AP.
    responsavel_inicio: Mapped[str | None] = mapped_column(Text, nullable=True)
    responsavel_fim: Mapped[str | None] = mapped_column(Text, nullable=True)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[str] = mapped_column(String(40), nullable=False)
