"""Provider SQLAlchemy assíncrono do parecer preliminar (versões em `ap_registros_diagnostico`)."""

import json
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.ap_registro_diagnostico import ApRegistroDiagnostico
from ..interfaces.parecer_provider_interface import ParecerProviderInterface

TIPO_PARECER = "PARECER_PRELIMINAR"
# Campos do controller (camelCase) → colunas, nas mudanças de status.
_COLUNAS = {
    "autor": "autor",
    "registradoEm": "registrado_em",
    "revisadoPor": "revisado_por",
    "revisadoEm": "revisado_em",
    "motivoDevolucao": "motivo_devolucao",
}
_JSON = {"autor", "revisado_por"}


def _dump(valor: Any) -> str:
    """Serializa responsáveis preservando acentuação."""
    return json.dumps(valor, ensure_ascii=False, separators=(",", ":"))


def _versao(registro: ApRegistroDiagnostico) -> dict[str, Any]:
    """Converte a linha no formato da API (camelCase)."""
    return {
        "id": registro.id,
        "casoNumero": registro.caso_numero,
        "versao": registro.versao,
        "versaoAnteriorId": registro.versao_anterior_id,
        "status": registro.status,
        "texto": registro.texto,
        "autor": json.loads(registro.autor) if registro.autor else None,
        "registradoEm": registro.registrado_em,
        "revisadoPor": json.loads(registro.revisado_por) if registro.revisado_por else None,
        "revisadoEm": registro.revisado_em,
        "motivoDevolucao": registro.motivo_devolucao,
    }


class ParecerSqliteProvider(ParecerProviderInterface):
    """Persistência APP_DB; participa da transação aberta pelo controller."""

    def __init__(self, session: AsyncSession):
        """Usa a sessão local da requisição (a auditoria confirma a transação)."""
        self.session = session

    async def _recarregar(self, versao_id: int) -> dict[str, Any]:
        """Relê a linha após um UPDATE condicional."""
        registro = await self.session.get(ApRegistroDiagnostico, versao_id)
        await self.session.refresh(registro)
        return _versao(registro)

    async def listar_versoes(self, caso_numero: str) -> list[dict[str, Any]]:
        """Versões do parecer em ordem crescente."""
        resultado = await self.session.execute(
            select(ApRegistroDiagnostico)
            .where(ApRegistroDiagnostico.caso_numero == caso_numero, ApRegistroDiagnostico.tipo == TIPO_PARECER)
            .order_by(ApRegistroDiagnostico.versao.asc())
        )
        return [_versao(item) for item in resultado.scalars().all()]

    async def criar_versao(
        self, caso_numero: str, texto: str, autor: dict[str, str], quando: str,
        caso_etapa_id: int | None, anterior: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Nova versão RASCUNHO; a unicidade (caso, tipo, versão) barra criações concorrentes."""
        registro = ApRegistroDiagnostico(
            caso_numero=caso_numero,
            tipo=TIPO_PARECER,
            caso_etapa_id=caso_etapa_id,
            versao=(anterior["versao"] + 1) if anterior else 1,
            versao_anterior_id=anterior["id"] if anterior else None,
            texto=texto,
            autor=_dump(autor),
            registrado_em=quando,
            status="RASCUNHO",
        )
        self.session.add(registro)
        await self.session.flush()
        return _versao(registro)

    async def atualizar_rascunho(
        self, versao_id: int, texto: str, autor: dict[str, str], quando: str
    ) -> dict[str, Any] | None:
        """UPDATE condicional: só altera enquanto a versão for RASCUNHO."""
        resultado = await self.session.execute(
            update(ApRegistroDiagnostico)
            .where(ApRegistroDiagnostico.id == versao_id, ApRegistroDiagnostico.status == "RASCUNHO")
            .values(texto=texto, autor=_dump(autor), registrado_em=quando)
        )
        if resultado.rowcount != 1:
            return None
        return await self._recarregar(versao_id)

    async def mudar_status(
        self, versao_id: int, de: str, para: str, campos: dict[str, Any] | None = None
    ) -> dict[str, Any] | None:
        """UPDATE condicional de status; só uma de duas ações simultâneas vence."""
        valores: dict[str, Any] = {"status": para}
        for chave, valor in (campos or {}).items():
            coluna = _COLUNAS[chave]
            valores[coluna] = _dump(valor) if coluna in _JSON else valor
        resultado = await self.session.execute(
            update(ApRegistroDiagnostico)
            .where(ApRegistroDiagnostico.id == versao_id, ApRegistroDiagnostico.status == de)
            .values(**valores)
        )
        if resultado.rowcount != 1:
            return None
        return await self._recarregar(versao_id)
