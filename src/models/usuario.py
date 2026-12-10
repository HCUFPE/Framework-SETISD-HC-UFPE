"""
Usuários, perfis (RBAC local) e escala de plantão da congelação.
================================================================
Segue `usuarios` e `usuarios_perfis` da seção 3 de docs/especificacao/04-modelo-dados.md (RF002):
o login é validado no AD; o perfil é atribuído dentro do sistema por um administrador do setor.
A escala diz qual residente está de plantão para a congelação em cada dia (RF020, RF024).

Nada é apagado: o perfil antigo fica inativo (histórico) e o usuário é inativado, não excluído.
"""
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Index, Integer, String, text

from ..resources.database import Base

PERFIL_ADMIN_SETOR = "ADMIN_SETOR"
PERFIL_RECEPCAO = "RECEPCAO"
PERFIL_MACROSCOPISTA = "MACROSCOPISTA"
PERFIL_TECNICO = "TECNICO"
PERFIL_RESIDENTE = "RESIDENTE"
PERFIL_PATOLOGISTA = "PATOLOGISTA"
PERFIL_CITOTECNICO = "CITOTECNICO"

# Ordem e nomes exibidos na tela de Administração.
ROTULOS_PERFIL = {
    PERFIL_RECEPCAO: "Recepção",
    PERFIL_MACROSCOPISTA: "Macroscopista",
    PERFIL_TECNICO: "Técnico",
    PERFIL_RESIDENTE: "Residente",
    PERFIL_PATOLOGISTA: "Patologista",
    PERFIL_CITOTECNICO: "Citotécnico",
    PERFIL_ADMIN_SETOR: "Administrador",
}


def _agora_utc() -> datetime:
    """Data e hora atuais em UTC."""
    return datetime.now(timezone.utc)


class Usuario(Base):
    """Usuário autorizado no PATLOG, com os dados lidos do AD no cadastro."""

    __tablename__ = "usuarios"

    login = Column(String, primary_key=True)
    nome = Column(String, nullable=False)
    matricula = Column(String, nullable=True)
    email = Column(String, nullable=True)
    lotacao = Column(String, nullable=True)
    ativo = Column(Boolean, nullable=False, default=True, server_default=text("1"))
    ultimo_acesso_em = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_agora_utc, nullable=False)
    updated_at = Column(DateTime, default=_agora_utc, onupdate=_agora_utc, nullable=False)


class UsuarioPerfil(Base):
    """Perfil atribuído a um usuário. Só um ativo por vez; os anteriores ficam como histórico."""

    __tablename__ = "usuarios_perfis"
    __table_args__ = (
        Index(
            "uq_usuario_perfil_ativo",
            "login",
            unique=True,
            sqlite_where=text("ativo = 1"),
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    login = Column(String, ForeignKey("usuarios.login"), nullable=False, index=True)
    perfil = Column(String, nullable=False)
    ativo = Column(Boolean, nullable=False, default=True, server_default=text("1"))
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False, default=_agora_utc)


class EscalaPlantaoCongelacao(Base):
    """Residente de plantão da congelação em um dia."""

    __tablename__ = "escalas_plantao_congelacao"

    dia = Column(Date, primary_key=True)
    residente_login = Column(String, ForeignKey("usuarios.login"), nullable=False)
    registrado_por = Column(String, nullable=False)
    registrado_em = Column(DateTime, nullable=False, default=_agora_utc)
