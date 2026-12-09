"""Contrato de persistência das máscaras de texto."""

from abc import ABC, abstractmethod
from typing import Any


class MascaraProviderInterface(ABC):
    """Cadastro de máscaras; a desativação substitui a exclusão."""

    @abstractmethod
    async def listar(self, etapa: str, somente_ativas: bool) -> list[dict[str, Any]]:
        """Máscaras da etapa, ordenadas por tipo de material e nome."""

    @abstractmethod
    async def buscar(self, mascara_id: int) -> dict[str, Any] | None:
        """Máscara pelo identificador, ativa ou não."""

    @abstractmethod
    async def criar(self, dados: dict[str, Any]) -> dict[str, Any]:
        """Grava uma nova máscara."""

    @abstractmethod
    async def atualizar(self, mascara_id: int, dados: dict[str, Any]) -> dict[str, Any]:
        """Altera nome, tipo de material, texto ou situação."""
