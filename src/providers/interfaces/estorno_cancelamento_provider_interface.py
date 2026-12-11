"""Contrato do estorno do recebimento e do cancelamento do exame (UC004, UC010) no banco local."""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional


class EstornoCancelamentoProviderInterface(ABC):
    """Leitura do exame e gravação do estorno ou do cancelamento, sempre com a não conformidade."""

    @abstractmethod
    async def obter_exame(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """
        Exame com o que a tela precisa, ou None.

        Campos do exame (id, numero_interno, tipo, codigo_solicitacao, etapa_atual, caminho_externo,
        recebido_por, recebido_em), `etapa_fluxo` (etapa no fluxo de Macroscopia/Processamento ou
        None se o material ainda não chegou lá), `congelacao_iniciada`, `congelacao_concluida`,
        `tem_laudo` e `nao_conformidades` (estornos e cancelamentos do exame, com o motivo).
        """

    @abstractmethod
    async def garantir_motivos(self, descricoes: List[str]) -> List[Dict[str, Any]]:
        """
        Motivos com as descrições informadas, na mesma ordem (id, descricao, exige_detalhamento).

        Os que faltarem são criados inativos, para não aparecerem na devolução da Recepção.
        """

    @abstractmethod
    async def obter_nome_usuario(self, login: str) -> Optional[str]:
        """Nome do usuário cadastrado na Administração, ou None."""

    @abstractmethod
    async def registrar(
        self,
        exame_id: int,
        nova_etapa: str,
        nao_conformidade: Dict[str, Any],
        usuario: str,
        momento: datetime,
    ) -> Dict[str, Any]:
        """
        Em uma transação: tira o exame do fluxo (`nova_etapa`) e grava a não conformidade.

        Levanta HTTPException 409 se o exame já tiver sido estornado ou cancelado por outra
        requisição. Retorna a não conformidade gravada com `id`.
        """
