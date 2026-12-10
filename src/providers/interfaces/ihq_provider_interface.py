"""Contrato de persistência do módulo de Imuno-histoquímica (`ap_exames_ihq`, rodadas e catálogos)."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any


class IhqProviderInterface(ABC):
    """Operações de leitura e persistência da bancada e catálogos de IHQ."""

    @abstractmethod
    async def listar_anticorpos(self, *, somente_ativos: bool = True) -> list[dict[str, Any]]:
        """Lista anticorpos do catálogo ordenados por nome."""

    @abstractmethod
    async def buscar_anticorpos_por_ids(self, ids: Sequence[int]) -> list[dict[str, Any]]:
        """Busca anticorpos pelos IDs informados."""

    @abstractmethod
    async def listar_laboratorios_externos(
        self, *, somente_ativos: bool = True
    ) -> list[dict[str, Any]]:
        """Lista laboratórios externos ordenados por nome."""

    @abstractmethod
    async def buscar_exame(self, codigo_interno_ihq: str) -> dict[str, Any] | None:
        """Retorna exame de IHQ com colunas promovidas e rodadas associadas."""

    @abstractmethod
    async def listar_exames_do_caso(self, caso_numero: str) -> list[dict[str, Any]]:
        """Lista todos os exames de IHQ vinculados a um caso."""

    @abstractmethod
    async def listar_rodadas(self, codigo_interno_ihq: str) -> list[dict[str, Any]]:
        """Lista rodadas de um exame em ordem crescente de `numero_rodada`."""

    @abstractmethod
    async def listar_rodadas_por_exames(
        self, codigos_internos: Sequence[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """Carrega em lote as rodadas e anticorpos ativos de vários exames IHQ."""

    @abstractmethod
    async def listar_blocos_ativos_por_casos(
        self, caso_numeros: Sequence[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """Busca itens de material em consulta única e filtra `BLOCO`/`CELL_BLOCK` ativos em Python."""

    @abstractmethod
    async def sincronizar_ihqs_legadas(self) -> int:
        """Garante catálogos provisórios e normaliza idempotentemente as 3 IHQs da demo em dev/test."""
