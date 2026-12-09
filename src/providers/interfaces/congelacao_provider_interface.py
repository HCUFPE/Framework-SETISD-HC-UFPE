"""Contrato de persistência da Congelação (RF024, UC014) no banco local."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class CongelacaoProviderInterface(ABC):
    """Lê e grava a congelação dos exames CO. Não acessa o AGHU."""

    @abstractmethod
    async def listar_fila(self, etapa: str) -> List[Dict[str, Any]]:
        """
        Lista os CO na etapa informada (a fila da Congelação), do recebido há mais tempo ao mais novo.

        Cada item traz os dados do exame e da congelação, sem as amostras.
        """

    @abstractmethod
    async def obter(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """
        Retorna o exame CO com a congelação e as amostras, ou None se o exame não existir ou não for CO.
        """

    @abstractmethod
    async def salvar(
        self, exame_id: int, alteracoes: Dict[str, Any], etapa_atual: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Grava as alterações da congelação (e, se informada, a nova etapa do exame) numa transação.

        Retorna o exame atualizado, no mesmo formato de `obter`.
        """
