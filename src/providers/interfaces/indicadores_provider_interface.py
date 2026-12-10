"""Contrato de leitura dos Indicadores e urgências (RF019, RF020, RF030) no banco local."""
from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any, Dict, List, Optional


class IndicadoresProviderInterface(ABC):
    """Só leitura. Datas em UTC sem fuso, como o SQLite guarda."""

    @abstractmethod
    async def listar_exames_em_aberto(self) -> List[Dict[str, Any]]:
        """
        Exames ativos ainda não liberados (fora do Arquivo, CO não concluído, não cancelados).

        Cada item: exame_id, numero_interno, tipo, urgente, etapa (a do fluxo, se houver),
        chegou_etapa_em, recebido_em, tipo_origem (tipo do exame de origem ou None),
        co_tem_laudo e co_laudo_copiado (só CO).
        """

    @abstractmethod
    async def listar_liberados(self, inicio: datetime, fim: datetime) -> List[Dict[str, Any]]:
        """Exames liberados em [inicio, fim): tipo, recebido_em e liberado_em."""

    @abstractmethod
    async def contar_nao_conformidades(self, inicio: datetime, fim: datetime) -> Dict[str, int]:
        """Não conformidades registradas no período: total e uma chave por ação."""

    @abstractmethod
    async def residente_de_plantao(self, dia: date) -> Optional[Dict[str, Any]]:
        """Residente da escala de plantão da congelação no dia (login e nome), ou None."""
