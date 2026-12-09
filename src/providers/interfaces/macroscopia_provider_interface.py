"""Contrato de persistência do registro de macroscopia e dos cassetes da clivagem."""

from abc import ABC, abstractmethod
from typing import Any


class MacroscopiaProviderInterface(ABC):
    """Rascunho, gravação com versão e consulta dos registros de macroscopia."""

    @abstractmethod
    async def buscar_por_ocorrencia(self, caso_etapa_id: int) -> dict[str, Any] | None:
        """Retorna o registro vinculado à ocorrência de etapa, se houver."""

    @abstractmethod
    async def buscar_ultimo_concluido(self, caso_numero: str) -> dict[str, Any] | None:
        """Retorna o registro concluído mais recente do caso."""

    @abstractmethod
    async def listar_concluidos(self, caso_numero: str) -> list[dict[str, Any]]:
        """Lista os registros concluídos do caso, do mais antigo ao mais recente."""

    @abstractmethod
    async def criar(self, caso_numero: str, caso_etapa_id: int, dados: dict[str, Any]) -> dict[str, Any]:
        """Cria o registro (versão 1) com os campos informados."""

    @abstractmethod
    async def atualizar(self, registro_id: int, versao_lida: int, dados: dict[str, Any]) -> dict[str, Any] | None:
        """Grava só se a versão ainda for a lida e o registro estiver em rascunho; senão retorna None."""

    @abstractmethod
    async def listar_cassetes(self, caso_numero: str) -> list[dict[str, Any]]:
        """Cassetes ativos do caso (itens `BLOCO` não removidos), na ordem de criação."""

    @abstractmethod
    async def proximo_codigo_cassete(self, caso_numero: str) -> str:
        """Código interno inédito no caso, contando também os cassetes removidos."""

    @abstractmethod
    async def criar_cassete(
        self, caso_numero: str, codigo: str, codigo_amostra: str, dados: dict[str, Any]
    ) -> dict[str, Any]:
        """Cria o cassete como item-filho da amostra em `ap_itens_material`."""

    @abstractmethod
    async def atualizar_cassete(self, codigo: str, dados: dict[str, Any]) -> dict[str, Any]:
        """Substitui o payload do cassete (inclusive a remoção lógica)."""

    # --- Laudo macroscópico versionado (add-macroscopy-report) ---

    @abstractmethod
    async def listar_laudos(self, caso_numero: str) -> list[dict[str, Any]]:
        """Versões do laudo macroscópico do caso, da 1 à vigente."""

    @abstractmethod
    async def registrar_versao_laudo(
        self, caso_numero: str, dados: dict[str, Any], substituir_id: int | None = None
    ) -> dict[str, Any] | None:
        """Grava nova versão; se `substituir_id`, a versão vigente passa a SUBSTITUIDO.

        Retorna None se a versão a substituir já não for a vigente (correção concorrente).
        """

    @abstractmethod
    async def sincronizar_laudos_legados(self) -> int:
        """Bancos de desenvolvimento: cria a versão 1 dos registros concluídos sem laudo."""

    @abstractmethod
    async def sincronizar_macroscopias_legadas(self) -> int:
        """Bancos de desenvolvimento: registro concluído para a macro da carga de demonstração."""

