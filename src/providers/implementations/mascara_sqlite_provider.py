"""Provider SQLAlchemy assíncrono das máscaras de texto."""

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...helpers.mascara_helper import lacunas
from ...models.ap_mascara_texto import ApMascaraTexto
from ..interfaces.mascara_provider_interface import MascaraProviderInterface


_CAMPOS = {
    "nome": "nome", "tipoMaterial": "tipo_material", "etapa": "etapa", "texto": "texto", "ativo": "ativo",
    "atualizadoPor": "atualizado_por", "atualizadoEm": "atualizado_em",
}


def _payload(item: ApMascaraTexto) -> dict[str, Any]:
    return {
        "id": item.id,
        "nome": item.nome,
        "tipoMaterial": item.tipo_material,
        "etapa": item.etapa,
        "texto": item.texto,
        "lacunas": lacunas(item.texto),
        "ativo": item.ativo,
        "criadoPor": json.loads(item.criado_por),
        "criadoEm": item.criado_em,
        "atualizadoPor": json.loads(item.atualizado_por),
        "atualizadoEm": item.atualizado_em,
    }


def _colunas(dados: dict[str, Any]) -> dict[str, Any]:
    valores = {coluna: dados[chave] for chave, coluna in _CAMPOS.items() if chave in dados}
    if "atualizado_por" in valores:
        valores["atualizado_por"] = json.dumps(valores["atualizado_por"], ensure_ascii=False)
    return valores


class MascaraSqliteProvider(MascaraProviderInterface):
    """Persistência APP_DB; participa da transação aberta pelo controller."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def listar(self, etapa: str, somente_ativas: bool) -> list[dict[str, Any]]:
        consulta = select(ApMascaraTexto).where(ApMascaraTexto.etapa == etapa)
        if somente_ativas:
            consulta = consulta.where(ApMascaraTexto.ativo.is_(True))
        resultado = await self.session.execute(consulta.order_by(ApMascaraTexto.tipo_material, ApMascaraTexto.nome))
        return [_payload(item) for item in resultado.scalars().all()]

    async def buscar(self, mascara_id: int) -> dict[str, Any] | None:
        item = await self.session.get(ApMascaraTexto, mascara_id)
        return _payload(item) if item else None

    async def criar(self, dados: dict[str, Any]) -> dict[str, Any]:
        item = ApMascaraTexto(
            criado_por=json.dumps(dados["atualizadoPor"], ensure_ascii=False), criado_em=dados["atualizadoEm"],
            **_colunas(dados),
        )
        self.session.add(item)
        await self.session.flush()
        return _payload(item)

    async def atualizar(self, mascara_id: int, dados: dict[str, Any]) -> dict[str, Any]:
        item = await self.session.get(ApMascaraTexto, mascara_id)
        for coluna, valor in _colunas(dados).items():
            setattr(item, coluna, valor)
        await self.session.flush()
        return _payload(item)
