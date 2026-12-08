"""Registro da análise macroscópica (`registro_macroscopia`, 04-modelo-dados.md)."""

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..resources.database import Base


SITUACOES_REGISTRO = ("RASCUNHO", "CONCLUIDO")
ROTAS_PROCESSAMENTO = ("HISTOTECNICO", "MANUAL")


class ApRegistroMacroscopia(Base):
    """Uma execução da macroscopia por ocorrência de etapa; concluído, torna-se imutável."""

    __tablename__ = "ap_registros_macroscopia"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    caso_numero: Mapped[str] = mapped_column(
        ForeignKey("ap_casos.numero_interno"), nullable=False, index=True
    )
    caso_etapa_id: Mapped[int] = mapped_column(
        ForeignKey("ap_casos_etapa.id"), nullable=False, unique=True
    )
    situacao: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    # Controle otimista (HC5 RNF005): cada gravação informa a versão lida.
    versao: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    tipo_material: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # Lista JSON [{"codigoAmostra", "numeroAmostra", "descricaoMaterial", "texto"}], indexada pelo item da amostra.
    descricoes_amostras: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    # Texto final do laudo da macro, gravado na conclusão como foi confirmado.
    descricao_macroscopica: Mapped[str | None] = mapped_column(Text, nullable=True)
    sobra_em_fixador: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    peso_gramas: Mapped[float | None] = mapped_column(Float, nullable=True)
    medidas: Mapped[str | None] = mapped_column(Text, nullable=True)
    rota_processamento: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Responsáveis no formato {"login", "nome"} derivado do token.
    responsavel: Mapped[str] = mapped_column(Text, nullable=False)
    criado_em: Mapped[str] = mapped_column(String(40), nullable=False)
    atualizado_em: Mapped[str] = mapped_column(String(40), nullable=False)
    registrado_em: Mapped[str | None] = mapped_column(String(40), nullable=True)
