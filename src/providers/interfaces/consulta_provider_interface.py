"""Contrato de leitura da Consulta e histórico (RF018, UC012) no banco local."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Sequence


class ConsultaProviderInterface(ABC):
    """Lê o que o sistema gravou sobre os exames. Só leitura: não grava nada e não acessa o AGHU."""

    @abstractmethod
    async def listar_codigos_lab(self) -> List[str]:
        """Retorna os códigos de laboratório do AGHU mapeados para os tipos de exame ativos."""

    @abstractmethod
    async def buscar_exames(
        self,
        numeros_internos: Sequence[str] = (),
        codigos_solicitacao: Sequence[str] = (),
        prontuarios: Sequence[str] = (),
        limite: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        Retorna os exames ativos que casam com qualquer um dos critérios (OU), do mais recente
        ao mais antigo. Critério vazio não filtra; todos vazios retornam lista vazia.

        Cada item: exame_id, numero_interno, tipo, codigo_solicitacao, prontuario, origem,
        unidade, urgente, etapa_atual (já considerando a etapa do fluxo), recebido_em.
        """

    @abstractmethod
    async def listar_recentes(self, limite: int = 50) -> List[Dict[str, Any]]:
        """
        Retorna os exames ativos mais recentes (pela data de recebimento), para a lista inicial
        da Consulta. Cada item tem os mesmos campos de `buscar_exames`.
        """

    @abstractmethod
    async def obter_exame(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """
        Retorna tudo o que a Consulta mostra de um exame ativo, ou None se ele não existir.

        Chaves: os campos de `buscar_exames` e mais `recebido_por`, `externo`, `referencia_hp`,
        `referencia_externa`, `fluxo` (etapa, chegou_setor_em, recebido_setor_por,
        responsavel_usuario ou None), `congelacao` (patologista_id, residente_id,
        tem_laudo_texto, laudo_copiado_aghu, laudo_copiado_em, concluido_em ou None; nunca o
        texto do laudo), `amostras` (com `cassetes`, cada um com `laminas`), `exame_origem`,
        `exames_derivados`, `nao_conformidades` (com `motivo`) e `eventos` (registros de
        `audit_logs` do exame: momento, usuario, acao, dados_novos já decodificado).
        """
