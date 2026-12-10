"""Modelo genérico de documentos anexados a casos, rodadas de IHQ ou etapas (`documento`, §2.8)."""

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..resources.database import Base


TIPOS_DOCUMENTO = (
    "RESULTADO_IHQ_EXTERNA",
    "LAUDO_MACROSCOPIA",
    "RELATORIO_ETAPA_EXTERNA",
    "LAUDO",
    "COMPROVANTE_ENVIO",
    "OUTRO",
)


class ApDocumento(Base):
    """Metadados de arquivo em armazenamento controlado; remoção é apenas lógica (`removido_em`)."""

    __tablename__ = "ap_documentos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    caso_numero: Mapped[str] = mapped_column(
        ForeignKey("ap_casos.numero_interno"), nullable=False, index=True
    )
    solicitacao_complementar_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rodada_ihq_id: Mapped[int | None] = mapped_column(
        ForeignKey("ap_rodadas_ihq.id"), nullable=True, index=True
    )
    caso_etapa_id: Mapped[int | None] = mapped_column(
        ForeignKey("ap_casos_etapa.id"), nullable=True, index=True
    )
    tipo_documento: Mapped[str] = mapped_column(String(40), nullable=False)
    nome_arquivo: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    tamanho_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hash_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    enviado_por: Mapped[str] = mapped_column(Text, nullable=False)
    enviado_em: Mapped[str] = mapped_column(String(40), nullable=False)
    removido_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
