"""Provider SQLAlchemy assíncrono do módulo genérico de documentos (`ap_documentos`)."""

from collections.abc import Sequence
import json
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.ap_documento import ApDocumento
from ..interfaces.documento_provider_interface import DocumentoProviderInterface


def _dump(valor: Any) -> str:
    """Serializa responsável preservando acentuação."""
    return json.dumps(valor, ensure_ascii=False, separators=(",", ":"))


def _payload(registro: ApDocumento) -> dict[str, Any]:
    """Converte `ApDocumento` para dicionário camelCase sem expor caminho interno de disco."""
    dados: dict[str, Any] = {
        "id": registro.id,
        "casoNumero": registro.caso_numero,
        "solicitacaoComplementarId": registro.solicitacao_complementar_id,
        "rodadaIhqId": registro.rodada_ihq_id,
        "casoEtapaId": registro.caso_etapa_id,
        "tipoDocumento": registro.tipo_documento,
        "nomeArquivo": registro.nome_arquivo,
        "mimeType": registro.mime_type,
        "tamanhoBytes": registro.tamanho_bytes,
        "hashSha256": registro.hash_sha256,
        "enviadoPor": json.loads(registro.enviado_por),
        "enviadoEm": registro.enviado_em,
        "removidoEm": registro.removido_em,
    }
    return dados


class DocumentoSqliteProvider(DocumentoProviderInterface):
    """Persistência APP_DB para metadados de documentos clínicos."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def listar(
        self,
        *,
        caso_numero: str | None = None,
        rodada_ihq_id: int | None = None,
        solicitacao_complementar_id: int | None = None,
        caso_etapa_id: int | None = None,
        tipo_documento: str | None = None,
        incluir_removidos: bool = False,
    ) -> list[dict[str, Any]]:
        """Lista documentos aplicando filtros opcionais e ocultando removidos por padrão."""
        filtros = []
        if not incluir_removidos:
            filtros.append(ApDocumento.removido_em.is_(None))
        if caso_numero:
            filtros.append(ApDocumento.caso_numero == caso_numero.strip().upper())
        if rodada_ihq_id is not None:
            filtros.append(ApDocumento.rodada_ihq_id == rodada_ihq_id)
        if solicitacao_complementar_id is not None:
            filtros.append(ApDocumento.solicitacao_complementar_id == solicitacao_complementar_id)
        if caso_etapa_id is not None:
            filtros.append(ApDocumento.caso_etapa_id == caso_etapa_id)
        if tipo_documento:
            filtros.append(ApDocumento.tipo_documento == tipo_documento.strip().upper())

        consulta = select(ApDocumento).order_by(ApDocumento.id.asc())
        if filtros:
            consulta = consulta.where(*filtros)
        resultado = await self.session.execute(consulta)
        return [_payload(item) for item in resultado.scalars().all()]

    async def buscar_por_id(
        self, documento_id: int, *, incluir_removido: bool = False
    ) -> dict[str, Any] | None:
        """Retorna metadados de um documento específico."""
        registro = await self.session.get(ApDocumento, documento_id)
        if registro is None:
            return None
        if not incluir_removido and registro.removido_em is not None:
            return None
        return _payload(registro)

    async def obter_armazenamento(self, documento_id: int) -> dict[str, Any] | None:
        """Retorna metadados e `storageKey` apenas se o documento existir e não estiver removido."""
        registro = await self.session.get(ApDocumento, documento_id)
        if registro is None or registro.removido_em is not None:
            return None
        return {**_payload(registro), "storageKey": registro.storage_key}

    async def criar(self, dados: dict[str, Any]) -> dict[str, Any]:
        """Persiste metadados de um documento sem fazer commit autônomo."""
        registro = ApDocumento(
            caso_numero=str(dados["casoNumero"]).strip().upper(),
            solicitacao_complementar_id=dados.get("solicitacaoComplementarId"),
            rodada_ihq_id=dados.get("rodadaIhqId"),
            caso_etapa_id=dados.get("casoEtapaId"),
            tipo_documento=str(dados["tipoDocumento"]).strip().upper(),
            nome_arquivo=str(dados["nomeArquivo"]).strip(),
            storage_key=str(dados["storageKey"]).strip(),
            mime_type=str(dados["mimeType"]).strip(),
            tamanho_bytes=dados.get("tamanhoBytes"),
            hash_sha256=dados.get("hashSha256"),
            enviado_por=_dump(dados["enviadoPor"]),
            enviado_em=dados["enviadoEm"],
            removido_em=dados.get("removidoEm"),
        )
        self.session.add(registro)
        await self.session.flush()
        return _payload(registro)

    async def remover_logicamente(
        self, documento_id: int, removido_em: str
    ) -> dict[str, Any] | None:
        """Marca `removido_em` de forma condicional sem apagar a linha do banco."""
        resultado = await self.session.execute(
            update(ApDocumento)
            .where(ApDocumento.id == documento_id, ApDocumento.removido_em.is_(None))
            .values(removido_em=removido_em)
        )
        if resultado.rowcount != 1:
            return None
        registro = await self.session.get(ApDocumento, documento_id)
        await self.session.refresh(registro)
        return _payload(registro)

    async def listar_rodadas_com_documento(self, rodada_ids: Sequence[int]) -> set[int]:
        """Consulta em lote quais rodadas possuem documentos ativos."""
        ids = [int(item) for item in rodada_ids if item is not None]
        if not ids:
            return set()
        resultado = await self.session.execute(
            select(ApDocumento.rodada_ihq_id)
            .where(
                ApDocumento.rodada_ihq_id.in_(ids),
                ApDocumento.removido_em.is_(None),
            )
            .distinct()
        )
        return {int(rodada_id) for rodada_id in resultado.scalars().all() if rodada_id is not None}
