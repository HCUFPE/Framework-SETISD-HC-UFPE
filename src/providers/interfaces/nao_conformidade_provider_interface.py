"""Contrato de leitura da relação de rejeitadas e não conformidades (RF011, RF019, UC013)."""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence


class NaoConformidadeProviderInterface(ABC):
    """Lê as não conformidades gravadas no banco local. Só leitura."""

    @abstractmethod
    async def listar_por_periodo(
        self,
        inicio: datetime,
        fim: datetime,
        motivo_id: Optional[int] = None,
        situacoes: Optional[Sequence[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Não conformidades registradas em [inicio, fim) (UTC, sem fuso), da mais recente à mais
        antiga. `situacoes` None não filtra.

        Cada item: id, codigo_solicitacao, identificacao_material, tipo_exame, exame_id,
        numero_interno, prontuario, origem e unidade (do exame, quando já recebido), momento,
        acao, motivo_id, motivo, detalhamento, situacao, resolvida_por, resolvida_em,
        registrado_por, registrado_em.
        """
