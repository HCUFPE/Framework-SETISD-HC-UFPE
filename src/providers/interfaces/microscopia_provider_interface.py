"""Contrato do provider da Microscopia, Laudos, Complementos e Laudo de IHQ."""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional


class MicroscopiaProviderInterface(ABC):
    """Persistência da fila da Microscopia, laudos, complementos e laudo próprio de IHQ."""

    @abstractmethod
    async def listar_coloracoes(self, somente_especiais: bool = False) -> List[Dict[str, Any]]:
        """Lista as colorações ativas."""

    @abstractmethod
    async def listar_profissionais(self, perfis: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Lista usuários ativos (filtrando por perfis quando informado)."""

    @abstractmethod
    async def listar_fila(self) -> Dict[str, Any]:
        """Retorna os exames a receber (AGUARDANDO_MICROSCOPIA) e os na fila da Microscopia."""

    @abstractmethod
    async def confirmar_chegada(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Confirma a chegada de um exame na Microscopia."""

    @abstractmethod
    async def obter_detalhe(self, exame_id: int, usuario: str) -> Optional[Dict[str, Any]]:
        """Retorna o exame completo na Microscopia (amostras, macro, blocos, lâminas, laudo, complementos, IHQ)."""

    @abstractmethod
    async def alterar_reserva_edicao(
        self, exame_id: int, usuario: str, assumir: bool, momento: datetime
    ) -> Dict[str, Any]:
        """Assume ou libera a reserva de edição concorrente do exame (RF029)."""

    @abstractmethod
    async def salvar_laudo(
        self, exame_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Cria ou atualiza o laudo em elaboração / pré-laudo / em discussão."""

    @abstractmethod
    async def aprovar_laudo(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Aprova o laudo do exame (exclusivo de patologista)."""

    @abstractmethod
    async def marcar_laudo_aghu(
        self, exame_id: int, registrado: bool, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Marca ou desmarca que o laudo foi registrado manualmente no AGHU."""

    @abstractmethod
    async def concluir_exame(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Encerra a Microscopia e envia o exame aprovado para o Arquivo."""

    @abstractmethod
    async def corrigir_macroscopia(
        self, exame_id: int, nova_descricao: str, justificativa: str, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Retifica a descrição macroscópica mantendo histórico imutável em `retificacoes`."""

    @abstractmethod
    async def retornar_setor(
        self, exame_id: int, tipo_retorno: str, motivo: str, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Devolve o exame à Macroscopia (correção) ou à Recepção (retorno por erro)."""

    @abstractmethod
    async def solicitar_complemento(
        self, exame_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Registra um pedido de complemento (recorte, coloração, revisão, IHQ ou rede terceirizada)."""

    @abstractmethod
    async def concluir_complemento(
        self, pedido_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Conclui um pedido de complemento, registra novas lâminas se houver e retorna à Microscopia."""

    @abstractmethod
    async def cancelar_complemento(self, pedido_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Cancela um pedido de complemento em aberto."""

    @abstractmethod
    async def obter_complemento(self, pedido_id: int) -> Optional[Dict[str, Any]]:
        """Retorna um pedido de complemento pelo id."""

    @abstractmethod
    async def registrar_retorno_rede(
        self, pedido_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Registra o retorno da rede terceirizada com PDF e data do laudo externo (RF017)."""

    # --- Laudo de IHQ (Tela 22 / UC018) ---

    @abstractmethod
    async def obter_detalhe_laudo_ihq(self, exame_id: int, usuario: str) -> Optional[Dict[str, Any]]:
        """Retorna os dados do exame IHQ na Microscopia com rodadas, anticorpos, HP de origem e laudo."""

    @abstractmethod
    async def salvar_laudo_ihq(
        self, exame_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Grava os resultados de positividade por anticorpo e o texto/situação do laudo do IHQ."""

    @abstractmethod
    async def aprovar_laudo_ihq(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Aprova o laudo próprio do IHQ (exclusivo de patologista)."""

    @abstractmethod
    async def concluir_laudo_ihq(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Conclui o IHQ (envia ao Arquivo), fecha o pedido no HP e devolve o HP à Microscopia."""

    @abstractmethod
    async def solicitar_nova_rodada_ihq(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        """Abre nova rodada de anticorpos mantendo o mesmo nº IH e retorna o exame à fila da IHQ."""

    @abstractmethod
    async def adicionar_anticorpo_ihq(
        self, exame_id: int, anticorpo_id: int, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Adiciona um anticorpo à rodada atual do exame IHQ no laudo (Tela 22)."""
