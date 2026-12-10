"""Modelos persistentes de Imuno-histoquímica: catálogos, rodadas e anticorpos por rodada."""

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..resources.database import Base


class ApAnticorpo(Base):
    """Catálogo de anticorpos/marcadores disponíveis para seleção na bancada de IHQ."""

    __tablename__ = "ap_anticorpos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    sigla: Mapped[str | None] = mapped_column(String(40), nullable=True)
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Usado apenas como sugestão inicial na bancada; a decisão fica congelada na rodada.
    disponivel_internamente_padrao: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_por: Mapped[str] = mapped_column(Text, nullable=False)
    criado_em: Mapped[str] = mapped_column(String(40), nullable=False)
    atualizado_por: Mapped[str] = mapped_column(Text, nullable=False)
    atualizado_em: Mapped[str] = mapped_column(String(40), nullable=False)


class ApLaboratorioExterno(Base):
    """Catálogo de laboratórios externos para rodadas terceirizadas de IHQ."""

    __tablename__ = "ap_laboratorios_externos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    tipo_servico: Mapped[str | None] = mapped_column(String(40), nullable=True)
    contato: Mapped[str | None] = mapped_column(String(160), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_por: Mapped[str] = mapped_column(Text, nullable=False)
    criado_em: Mapped[str] = mapped_column(String(40), nullable=False)
    atualizado_por: Mapped[str] = mapped_column(Text, nullable=False)
    atualizado_em: Mapped[str] = mapped_column(String(40), nullable=False)


class ApRodadaIhq(Base):
    """Rodada sequencial de reações sob o mesmo código `IH-XXXX/AA`."""

    __tablename__ = "ap_rodadas_ihq"
    __table_args__ = (
        UniqueConstraint(
            "codigo_interno_ihq", "numero_rodada", name="uq_ap_rodadas_ihq_exame_numero"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo_interno_ihq: Mapped[str] = mapped_column(
        ForeignKey("ap_exames_ihq.codigo_interno"), nullable=False, index=True
    )
    numero_rodada: Mapped[int] = mapped_column(Integer, nullable=False)
    via_execucao: Mapped[str] = mapped_column(String(20), nullable=False)
    laboratorio_externo_id: Mapped[int | None] = mapped_column(
        ForeignKey("ap_laboratorios_externos.id"), nullable=True
    )
    blocos_selecionados: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    responsavel: Mapped[str | None] = mapped_column(Text, nullable=True)
    iniciada_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
    enviada_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
    recebida_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
    concluida_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[str] = mapped_column(String(40), nullable=False)
    atualizado_em: Mapped[str] = mapped_column(String(40), nullable=False)


class ApRodadaIhqAnticorpo(Base):
    """Anticorpo selecionado em uma rodada de IHQ, com disponibilidade congelada e soft delete."""

    __tablename__ = "ap_rodadas_ihq_anticorpos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rodada_ihq_id: Mapped[int] = mapped_column(
        ForeignKey("ap_rodadas_ihq.id"), nullable=False, index=True
    )
    anticorpo_id: Mapped[int] = mapped_column(
        ForeignKey("ap_anticorpos.id"), nullable=False, index=True
    )
    disponibilidade_verificada: Mapped[str] = mapped_column(String(20), nullable=False)
    # Exclusivo para nota técnica da reação; leitura positivo/negativo pertence ao laudo médico.
    observacao_tecnica: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    removido_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
