"""Contrato de persistência das passagens do caso por etapa (`caso_etapa`)."""

from abc import ABC, abstractmethod
from typing import Any


class CasoEtapaProviderInterface(ABC):
    """Base compartilhada pelas filas setoriais (Macroscopia, Processamento, Microscopia)."""

    @abstractmethod
    async def registrar_etapas(self, caso_numero: str, etapas: list[dict[str, Any]]) -> None:
        """Insere as ocorrências ainda inexistentes (por sequência), sem alterar as já gravadas."""

    @abstractmethod
    async def listar_etapas(self, caso_numero: str) -> list[dict[str, Any]]:
        """Lista as ocorrências do caso em ordem de sequência, no formato `CasoEtapa` do Vue."""

    @abstractmethod
    async def buscar_ocorrencia_ativa(
        self, caso_numero: str, etapa: str, codigo_interno_ihq: str | None = None
    ) -> dict[str, Any] | None:
        """Retorna a ocorrência mais recente da etapa ainda não concluída nem dispensada."""

    @abstractmethod
    async def iniciar_ocorrencia(
        self, ocorrencia_id: int, responsavel: dict[str, str], iniciada_em: str
    ) -> dict[str, Any] | None:
        """Muda PENDENTE para EM_ANDAMENTO de forma condicional; retorna None se já mudou."""

    @abstractmethod
    async def concluir_ocorrencia(
        self, ocorrencia_id: int, responsavel: dict[str, str], concluida_em: str
    ) -> dict[str, Any] | None:
        """Muda EM_ANDAMENTO para CONCLUIDA de forma condicional; retorna None se já mudou."""

    @abstractmethod
    async def abrir_ocorrencia(
        self,
        caso_numero: str,
        etapa: str,
        observacao: str | None = None,
        codigo_interno_ihq: str | None = None,
    ) -> dict[str, Any]:
        """Cria a ocorrência PENDENTE seguinte (próxima sequência) para a etapa informada."""

    @abstractmethod
    async def dispensar_ocorrencia(
        self, ocorrencia_id: int, responsavel: dict[str, str], quando: str, observacao: str
    ) -> dict[str, Any] | None:
        """Encerra uma ocorrência ativa como DISPENSADA (retorno ou interrupção); None se já não estava ativa."""

    @abstractmethod
    async def listar_fila(self, etapa: str, status_excluidos: set[str]) -> list[dict[str, Any]]:
        """Lista, numa única consulta, os casos com ocorrência ativa na etapa e dados da solicitação."""

    @abstractmethod
    async def sincronizar_casos_legados(self) -> int:
        """Cria ocorrências para casos gravados antes da tabela existir; retorna quantas criou."""
