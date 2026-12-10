"""Contrato de persistência do parecer preliminar (`registro_diagnostico` tipo PARECER_PRELIMINAR)."""

from abc import ABC, abstractmethod
from typing import Any


class ParecerProviderInterface(ABC):
    """Versões do parecer de um caso; as mudanças de status são condicionais (concorrência)."""

    @abstractmethod
    async def listar_versoes(self, caso_numero: str) -> list[dict[str, Any]]:
        """Lista as versões do parecer do caso em ordem crescente de versão."""

    @abstractmethod
    async def criar_versao(
        self, caso_numero: str, texto: str, autor: dict[str, str], quando: str,
        caso_etapa_id: int | None, anterior: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Cria um RASCUNHO com versão = anterior + 1 (ou 1); colisão de versão vira IntegrityError."""

    @abstractmethod
    async def atualizar_rascunho(
        self, versao_id: int, texto: str, autor: dict[str, str], quando: str
    ) -> dict[str, Any] | None:
        """Atualiza o texto se a versão ainda for RASCUNHO; None se outra operação a mudou."""

    @abstractmethod
    async def mudar_status(
        self, versao_id: int, de: str, para: str, campos: dict[str, Any] | None = None
    ) -> dict[str, Any] | None:
        """Muda o status só se ele ainda for `de`, gravando `campos`; None se outra operação agiu antes."""
