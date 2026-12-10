"""Contrato do provider da Imuno-histoquímica (IHQ - RF013, UC017)."""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional


class IhqProviderInterface(ABC):
    """Persistência da fila da IHQ e das rodadas técnicas de anticorpos."""

    @abstractmethod
    async def listar_anticorpos(self) -> List[Dict[str, Any]]:
        """Lista os anticorpos ativos da lista fechada."""

    @abstractmethod
    async def listar_fila(self) -> Dict[str, Any]:
        """Retorna os IHQ a receber e os em rotina técnica na fila da IHQ."""

    @abstractmethod
    async def confirmar_chegada(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Confirma o recebimento físico/eletrônico do exame IHQ no setor."""

    @abstractmethod
    async def obter_detalhe(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """Retorna o exame IHQ com HP de origem, blocos do HP, rodadas e anticorpos."""

    @abstractmethod
    async def salvar_rodada(
        self, exame_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Grava blocos, anticorpos, responsável técnico e quantidade de lâminas da rodada aberta."""

    @abstractmethod
    async def concluir_rodada(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Marca a rodada como LAMINAS_PRONTAS e encaminha o IHQ para a fila da Microscopia."""
