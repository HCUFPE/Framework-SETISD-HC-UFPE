"""Laudo versionado (`registro_diagnostico`, 04-modelo-dados.md); por ora só o tipo `LAUDO_MACROSCOPICO`."""

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..resources.database import Base


TIPOS_REGISTRO_DIAGNOSTICO = ("LAUDO_MACROSCOPICO",)
# Laudo guardado no sistema (D1, 08/12), ainda sem fluxo de aprovação. A vigente é a única não substituída.
STATUS_REGISTRO_DIAGNOSTICO = ("CONCLUIDO", "SUBSTITUIDO")


class ApRegistroDiagnostico(Base):
    """Uma versão do laudo; nunca é alterada além da passagem a `SUBSTITUIDO`."""

    __tablename__ = "ap_registros_diagnostico"
    __table_args__ = (UniqueConstraint("caso_numero", "tipo", "versao", name="uq_ap_registros_diagnostico_versao"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    caso_numero: Mapped[str] = mapped_column(ForeignKey("ap_casos.numero_interno"), nullable=False, index=True)
    tipo: Mapped[str] = mapped_column(String(40), nullable=False)
    caso_etapa_id: Mapped[int | None] = mapped_column(ForeignKey("ap_casos_etapa.id"), nullable=True)
    registro_macroscopia_id: Mapped[int | None] = mapped_column(ForeignKey("ap_registros_macroscopia.id"), nullable=True)
    versao: Mapped[int] = mapped_column(Integer, nullable=False)
    versao_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("ap_registros_diagnostico.id"), nullable=True)
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    # Autor no formato {"login", "nome"} derivado do token.
    autor: Mapped[str] = mapped_column(Text, nullable=False)
    registrado_em: Mapped[str] = mapped_column(String(40), nullable=False)
    motivo_correcao: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
