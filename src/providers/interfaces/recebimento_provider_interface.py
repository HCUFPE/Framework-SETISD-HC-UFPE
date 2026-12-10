from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


class RecebimentoProviderInterface(ABC):
    """Contrato de persistência do recebimento no banco local da aplicação."""

    @abstractmethod
    async def listar_bancadas(self) -> Dict[str, Dict[str, str]]:
        """Retorna tipo (`bancada`) e prefixo dos laboratórios ativos, por `codigo_lab`."""
        pass

    @abstractmethod
    async def listar_status_item(self) -> Dict[str, Dict[str, Any]]:
        """Retorna os status de item configurados, por código."""
        pass

    @abstractmethod
    async def listar_siglas(self) -> Dict[str, Dict[str, Any]]:
        """
        Retorna as siglas ativas, por sigla, com `codigo_lab`, `procedimento_id`,
        `exige_descricao` e `prefixo` (nulo quando vale o prefixo do laboratório).
        """
        pass

    @abstractmethod
    async def listar_procedimentos_hp(self) -> List[Dict[str, Any]]:
        """Retorna os procedimentos de HP ativos."""
        pass

    @abstractmethod
    async def obter_procedimento_hp(self, procedimento_id: int) -> Optional[Dict[str, Any]]:
        """Retorna um procedimento ativo pelo id, ou None se ele não existir ou estiver inativo."""
        pass

    @abstractmethod
    async def listar_motivos(self) -> List[Dict[str, Any]]:
        """Retorna os motivos de não conformidade ativos, com `exige_detalhamento`."""
        pass

    @abstractmethod
    async def obter_motivo(self, motivo_id: int) -> Optional[Dict[str, Any]]:
        """Retorna um motivo ativo pelo id, ou None se ele não existir ou estiver inativo."""
        pass

    @abstractmethod
    async def listar_exames_da_solicitacao(self, codigo_solicitacao: str) -> List[Dict[str, Any]]:
        """Retorna os exames recebidos da solicitação, do mais antigo ao mais recente."""
        pass

    @abstractmethod
    async def listar_historico_da_solicitacao(self, codigo_solicitacao: str) -> List[Dict[str, Any]]:
        """
        Retorna os exames da solicitação com tudo o que foi gravado sobre eles.

        Além dos campos de `listar_exames_da_solicitacao`, cada exame traz `quantidade_pecas`,
        `procedimento`, `referencia_hp`, `numero_exame_origem` e `amostras` (com `conferencia`).
        """
        pass

    @abstractmethod
    async def listar_nao_conformidades_da_solicitacao(
        self, codigo_solicitacao: str
    ) -> List[Dict[str, Any]]:
        """Retorna as não conformidades da solicitação, da mais antiga à mais recente."""
        pass

    @abstractmethod
    async def listar_exames_das_solicitacoes(
        self, codigos_solicitacao: List[str]
    ) -> List[Dict[str, Any]]:
        """Retorna os exames recebidos de várias solicitações, para a lista da Recepção."""
        pass

    @abstractmethod
    async def listar_nao_conformidades_pendentes_das_solicitacoes(
        self, codigos_solicitacao: List[str]
    ) -> List[Dict[str, Any]]:
        """Retorna as não conformidades aguardando nova amostra de várias solicitações."""
        pass

    @abstractmethod
    async def listar_codigos_com_exame_recebido(self, tipo: str) -> List[str]:
        """Retorna os códigos das solicitações que já têm exame recebido do tipo informado."""
        pass

    @abstractmethod
    async def listar_tipos_recebidos(self) -> List[Tuple[str, str]]:
        """Retorna os pares (código da solicitação, tipo do exame) já recebidos no sistema."""
        pass

    @abstractmethod
    async def obter_exame(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """Retorna o exame com as amostras (cada uma com `id`) e o procedimento, ou None."""
        pass

    @abstractmethod
    async def obter_exame_por_numero_interno(self, numero_interno: str) -> Optional[Dict[str, Any]]:
        """Retorna o exame com o nº interno informado, ou None."""
        pass

    @abstractmethod
    async def registrar_recebimento(
        self,
        exames: List[Dict[str, Any]],
        usuario: str,
        momento: datetime,
    ) -> List[Dict[str, Any]]:
        """
        Grava os exames recebidos e gera o nº interno de cada um em uma única transação.

        Cada exame traz `prefixo` (sequência do nº interno) e, opcionalmente,
        `vincular_ao_tipo`: o exame de origem é o daquele tipo gravado na mesma chamada ou já
        recebido na solicitação. Na mesma transação, as não conformidades aguardando nova amostra
        da solicitação e do tipo passam a RECEBIDA_DEPOIS; os ids vão em
        `nao_conformidades_resolvidas`. Nada é gravado se um exame falhar. Levanta HTTPException
        409 se algum tipo já tiver sido recebido e 503 se o banco continuar ocupado.
        """
        pass

    @abstractmethod
    async def prever_numeros_internos(
        self, codigo_solicitacao: str, prefixos_por_tipo: Dict[str, str], ano: int
    ) -> Dict[str, str]:
        """
        Prévia do nº interno que cada tipo vai receber, sem reservar a sequência.

        O exame estornado da solicitação mantém o seu nº (UC004). Exames estornados não contam
        como recebidos nas demais consultas deste provider: a solicitação volta a ser recebível e
        `registrar_recebimento` recebe o mesmo exame de novo.
        """
        pass

    @abstractmethod
    async def registrar_nao_conformidades(
        self,
        registros: List[Dict[str, Any]],
        usuario: str,
        momento: datetime,
    ) -> List[Dict[str, Any]]:
        """Grava as não conformidades em uma única transação e as retorna com `id`."""
        pass

    @abstractmethod
    async def obter_nao_conformidade(self, nao_conformidade_id: int) -> Optional[Dict[str, Any]]:
        """Retorna a não conformidade com a descrição do motivo, ou None."""
        pass

    @abstractmethod
    async def contar_impressoes(
        self,
        tipo: str,
        exame_id: Optional[int] = None,
        nao_conformidade_id: Optional[int] = None,
    ) -> int:
        """Conta as impressões já registradas do tipo para o exame ou para a não conformidade."""
        pass

    @abstractmethod
    async def registrar_impressao(self, dados: Dict[str, Any], usuario: str, momento: datetime) -> Dict[str, Any]:
        """
        Grava uma impressão. `dados` traz `tipo`, `exame_id`, `amostra_id`,
        `nao_conformidade_id` e `reimpressao`.
        """
        pass
