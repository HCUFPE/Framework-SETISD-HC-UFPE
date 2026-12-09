"""Máscara de texto por tipo de material (`mascara_texto`, 04-modelo-dados.md)."""

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..resources.database import Base


class ApMascaraTexto(Base):
    """Texto pré-preenchido com lacunas; nunca é excluído, só desativado."""

    __tablename__ = "ap_mascaras_texto"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    tipo_material: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    etapa: Mapped[str] = mapped_column(String(30), nullable=False, default="MACROSCOPIA")
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Responsáveis no formato {"login", "nome"} derivado do token.
    criado_por: Mapped[str] = mapped_column(Text, nullable=False)
    criado_em: Mapped[str] = mapped_column(String(40), nullable=False)
    atualizado_por: Mapped[str] = mapped_column(Text, nullable=False)
    atualizado_em: Mapped[str] = mapped_column(String(40), nullable=False)
