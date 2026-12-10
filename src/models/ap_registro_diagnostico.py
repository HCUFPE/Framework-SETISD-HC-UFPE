"""Registro diagnóstico versionado (`registro_diagnostico`, 04-modelo-dados.md).

Tipos: `LAUDO_MACROSCOPICO` (laudo da macro) e `PARECER_PRELIMINAR` (parecer do residente,
D-001). No parecer, só o RASCUNHO é editável; uma versão enviada muda apenas de status, e a
correção após devolução cria nova versão (D-003).
"""

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..resources.database import Base


TIPOS_REGISTRO_DIAGNOSTICO = ("LAUDO_MACROSCOPICO", "PARECER_PRELIMINAR")
# Laudo da macro guardado no sistema (D1, 08/12): a vigente é a única não substituída.
STATUS_REGISTRO_DIAGNOSTICO = ("CONCLUIDO", "SUBSTITUIDO")
# Parecer preliminar: DEVOLVIDO é do parecer (D-003), não o status de caso DEVOLVIDO (devolução de material).
STATUS_PARECER = ("RASCUNHO", "EM_REVISAO", "DEVOLVIDO", "APROVADO", "SUBSTITUIDO")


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
    # Revisão do parecer pelo patologista (aprovação ou devolução); revisor no formato {"login", "nome"}.
    revisado_por: Mapped[str | None] = mapped_column(Text, nullable=True)
    revisado_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
    motivo_devolucao: Mapped[str | None] = mapped_column(Text, nullable=True)
