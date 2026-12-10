"""Contrato de leitura do Painel da Coordenação (somente dados agregáveis, sem paciente)."""

from abc import ABC, abstractmethod
from typing import Any


class PainelProviderInterface(ABC):
    """Fonte dos indicadores do painel. Nunca retorna dados identificáveis do paciente."""

    @abstractmethod
    async def listar_casos(self) -> list[dict[str, Any]]:
        """Lista os casos como `{numeroInterno, tipoExame, status, urgente}`, sem a solicitação."""

    @abstractmethod
    async def listar_ocorrencias(self) -> list[dict[str, Any]]:
        """Lista as ocorrências de etapa: `{casoNumero, etapa, sequencia, status, iniciadaEm, concluidaEm, criadoEm}`."""

    @abstractmethod
    async def contar_solicitacoes_aguardando(self) -> int:
        """Conta os códigos de solicitação AGHU aguardando recebimento (só o número, nenhuma coluna)."""
