"""Contrato de persistência do módulo genérico de documentos clínicos (`ap_documentos`)."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any


class DocumentoProviderInterface(ABC):
    """Consultas e persistência desacopladas de módulos específicos (IHQ, etapas externas, laudos)."""

    @abstractmethod
    async def listar(
        self,
        *,
        caso_numero: str | None = None,
        rodada_ihq_id: int | None = None,
        solicitacao_complementar_id: int | None = None,
        caso_etapa_id: int | None = None,
        tipo_documento: str | None = None,
        incluir_removidos: bool = False,
    ) -> list[dict[str, Any]]:
        """Lista metadados de documentos ativos (ou incluindo removidos logicamente)."""

    @abstractmethod
    async def buscar_por_id(
        self, documento_id: int, *, incluir_removido: bool = False
    ) -> dict[str, Any] | None:
        """Retorna metadados de um documento pelo identificador."""

    @abstractmethod
    async def obter_armazenamento(self, documento_id: int) -> dict[str, Any] | None:
        """Retorna metadados e `storageKey` de um documento ativo para download controlado."""

    @abstractmethod
    async def criar(self, dados: dict[str, Any]) -> dict[str, Any]:
        """Registra metadados de um novo documento na transação corrente."""

    @abstractmethod
    async def remover_logicamente(
        self, documento_id: int, removido_em: str
    ) -> dict[str, Any] | None:
        """Marca `removido_em` sem executar `DELETE` físico."""

    @abstractmethod
    async def listar_rodadas_com_documento(self, rodada_ids: Sequence[int]) -> set[int]:
        """Retorna os IDs das rodadas de IHQ que possuem ao menos um documento ativo."""
