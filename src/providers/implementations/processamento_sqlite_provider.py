"""Provider SQLAlchemy assíncrono das lâminas do Processamento técnico."""

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...helpers.item_material_helper import PREFIXO_LAMINA, proximo_codigo, sufixo_sequencial
from ...models.ap_reception import ApItemMaterial
from ..interfaces.processamento_provider_interface import ProcessamentoProviderInterface


def _lamina(item: ApItemMaterial) -> dict[str, Any]:
    """Item `LAMINA` no formato da bancada: código, cassete de origem e coloração."""
    return {**json.loads(item.payload), "codigo": item.codigo, "codigoCassete": item.codigo_pai}


class ProcessamentoSqliteProvider(ProcessamentoProviderInterface):
    """Persistência APP_DB em `ap_itens_material`; participa da transação do controller."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def _itens_lamina(self, caso_numero: str) -> list[ApItemMaterial]:
        resultado = await self.session.execute(
            select(ApItemMaterial).where(ApItemMaterial.caso_numero == caso_numero)
        )
        return [item for item in resultado.scalars().all() if json.loads(item.payload).get("tipoItem") == "LAMINA"]

    async def listar_laminas(self, caso_numero: str, incluir_removidas: bool = False) -> list[dict[str, Any]]:
        laminas = [_lamina(item) for item in await self._itens_lamina(caso_numero)]
        if not incluir_removidas:
            laminas = [item for item in laminas if not item.get("removidoEm")]
        # Lâminas legadas da carga de demonstração (ex.: `HP-0005/26-A-01`) não têm sufixo `-L{n}`.
        return sorted(laminas, key=lambda item: (
            item.get("criadoEm") or "",
            sufixo_sequencial(item["codigo"], caso_numero, PREFIXO_LAMINA) or 0,
            item["codigo"],
        ))

    async def proximo_codigo_lamina(self, caso_numero: str) -> str:
        # Opaco e sem dado pessoal (04-modelo-dados.md), como o do cassete; nunca reaproveitado.
        return proximo_codigo(caso_numero, PREFIXO_LAMINA, [item.codigo for item in await self._itens_lamina(caso_numero)])

    async def criar_lamina(
        self, caso_numero: str, codigo: str, codigo_cassete: str, dados: dict[str, Any]
    ) -> dict[str, Any]:
        item = ApItemMaterial(
            codigo=codigo, caso_numero=caso_numero, codigo_pai=codigo_cassete,
            payload=json.dumps(dados, ensure_ascii=False),
        )
        self.session.add(item)
        await self.session.flush()
        return _lamina(item)

    async def atualizar_lamina(self, codigo: str, dados: dict[str, Any]) -> dict[str, Any]:
        item = await self.session.get(ApItemMaterial, codigo)
        item.payload = json.dumps(dados, ensure_ascii=False)
        await self.session.flush()
        return _lamina(item)
