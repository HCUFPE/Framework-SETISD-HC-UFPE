"""Contrato de persistência da Administração: usuários, perfis (RF002) e escala de plantão."""
from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any, Dict, List, Optional


class AdministracaoProviderInterface(ABC):
    """Lê e grava usuários, perfis e escala no banco local. Não acessa o AD."""

    @abstractmethod
    async def listar_usuarios(self) -> List[Dict[str, Any]]:
        """
        Usuários cadastrados, por nome. Cada um: login, nome, email, lotacao, ativo,
        ultimo_acesso_em e perfil (o ativo, ou None).
        """

    @abstractmethod
    async def obter_usuario(self, login: str) -> Optional[Dict[str, Any]]:
        """Usuário pelo login, no formato de `listar_usuarios`, ou None."""

    @abstractmethod
    async def criar_usuario(self, dados: Dict[str, Any], perfil: str, registrado_por: str) -> Dict[str, Any]:
        """Grava o usuário (login, nome, email, lotacao) e o perfil ativo numa transação."""

    @abstractmethod
    async def alterar_perfil(self, login: str, perfil: str, registrado_por: str) -> Dict[str, Any]:
        """Inativa o perfil atual e grava o novo como ativo (o anterior fica no histórico)."""

    @abstractmethod
    async def alterar_situacao(self, login: str, ativo: bool) -> Dict[str, Any]:
        """Ativa ou inativa o usuário."""

    @abstractmethod
    async def registrar_acesso(self, login: str, momento: datetime) -> None:
        """Grava o último acesso do usuário."""

    @abstractmethod
    async def listar_escala(self, inicio: date, fim: date) -> List[Dict[str, Any]]:
        """Dias da escala em [inicio, fim], com residente_login e residente_nome."""

    @abstractmethod
    async def salvar_escala(
        self, dias: List[Dict[str, Any]], registrado_por: str
    ) -> List[Dict[str, Any]]:
        """
        Grava a escala numa transação. Cada item: dia e residente_login (None tira o dia da
        escala). Retorna o que mudou: dia, antes e depois (logins ou None).
        """
