from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from ..resources.database import Base


def _agora_utc() -> datetime:
    return datetime.now(timezone.utc)


class FluxoExame(Base):
    """Controla em qual setor o exame está, quem bloqueou e o texto da macroscopia."""

    __tablename__ = "fluxo_exames"
    __table_args__ = (UniqueConstraint("exame_id", name="uq_fluxo_exame_id"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False, index=True)
    etapa_atual = Column(String, nullable=False, index=True)
    # Valores: MACROSCOPIA, AGUARDANDO_PROCESSAMENTO, PROCESSAMENTO, AGUARDANDO_MICROSCOPIA, MICROSCOPIA
    substatus = Column(String, nullable=True)
    badge_texto = Column(String, nullable=True)
    badge_cor = Column(String, nullable=True)

    chegou_setor_em = Column(DateTime, nullable=False, default=_agora_utc)
    recebido_setor_por = Column(String, nullable=False)

    responsavel_usuario = Column(String, nullable=True)
    responsavel_desde = Column(DateTime, nullable=True)

    mascara_utilizada = Column(String, nullable=True)
    descricao_macroscopica = Column(Text, nullable=True)

    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    updated_at = Column(DateTime, default=_agora_utc, onupdate=_agora_utc, nullable=False)


class Cassete(Base):
    """Cassete gerado na Macroscopia e rastreado nas 5 etapas do Processamento."""

    __tablename__ = "cassetes"
    __table_args__ = (UniqueConstraint("exame_id", "codigo", name="uq_cassete_exame_codigo"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False, index=True)
    codigo = Column(String, nullable=False)  # A, B, C...
    amostra_numero = Column(Integer, nullable=False)
    amostra_topografia = Column(String, nullable=False)
    fragmentos = Column(String, nullable=False)
    processamento = Column(String, nullable=False, default="Histotécnico")
    coloracao = Column(String, nullable=False, default="HE")

    histotecnico_em = Column(DateTime, nullable=True)
    histotecnico_por = Column(String, nullable=True)
    inclusao_em = Column(DateTime, nullable=True)
    inclusao_por = Column(String, nullable=True)
    corte_em = Column(DateTime, nullable=True)
    corte_por = Column(String, nullable=True)
    coloracao_he_em = Column(DateTime, nullable=True)
    coloracao_he_por = Column(String, nullable=True)
    montagem_em = Column(DateTime, nullable=True)
    montagem_por = Column(String, nullable=True)

    created_at = Column(DateTime, default=_agora_utc, nullable=False)


class Lamina(Base):
    """Lâminas automáticas (HE) e extras (colorações especiais) de um exame."""

    __tablename__ = "laminas"
    __table_args__ = (UniqueConstraint("exame_id", "codigo", name="uq_lamina_exame_codigo"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=False, index=True)
    cassete_id = Column(Integer, ForeignKey("cassetes.id"), nullable=False, index=True)
    cassete_codigo = Column(String, nullable=False)
    codigo = Column(String, nullable=False)  # A1, A2, B1...
    coloracao = Column(String, nullable=False)
    origem = Column(String, nullable=False)
    situacao = Column(String, nullable=False, default="Aguardando corte")
    distribuir_para = Column(String, nullable=True)

    created_at = Column(DateTime, default=_agora_utc, nullable=False)