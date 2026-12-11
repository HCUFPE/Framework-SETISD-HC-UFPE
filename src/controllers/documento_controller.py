"""Controller do módulo genérico de documentos clínicos (`/api/ap/documentos`)."""

from pathlib import Path
from typing import Any

from fastapi import HTTPException

from ..config import settings
from ..providers.interfaces.documento_provider_interface import DocumentoProviderInterface


class DocumentoController:
    """Regras de listagem, consulta e download seguro de documentos clínicos."""

    def __init__(self, provider: DocumentoProviderInterface):
        self.provider = provider

    async def listar(
        self,
        *,
        caso_numero: str | None = None,
        rodada_ihq_id: int | None = None,
        solicitacao_complementar_id: int | None = None,
        caso_etapa_id: int | None = None,
        tipo_documento: str | None = None,
    ) -> list[dict[str, Any]]:
        """Lista documentos ativos filtrados pelos vínculos opcionais."""
        return await self.provider.listar(
            caso_numero=caso_numero,
            rodada_ihq_id=rodada_ihq_id,
            solicitacao_complementar_id=solicitacao_complementar_id,
            caso_etapa_id=caso_etapa_id,
            tipo_documento=tipo_documento,
        )

    async def buscar(self, documento_id: int) -> dict[str, Any]:
        """Retorna metadados de um documento ativo ou 404 se ausente/removido."""
        registro = await self.provider.buscar_por_id(documento_id)
        if registro is None:
            raise HTTPException(status_code=404, detail="Documento não encontrado.")
        return registro

    async def resolver_download(self, documento_id: int) -> tuple[Path, dict[str, Any]]:
        """Valida o caminho do arquivo dentro de `AP_DOCUMENTS_DIR` antes de entregar o binário."""
        registro = await self.provider.obter_armazenamento(documento_id)
        if registro is None:
            raise HTTPException(status_code=404, detail="Documento não encontrado.")

        diretorio_base = Path(settings.AP_DOCUMENTS_DIR).resolve()
        storage_key = Path(registro["storageKey"])
        if storage_key.is_absolute():
            raise HTTPException(status_code=404, detail="Arquivo do documento não encontrado.")

        caminho_arquivo = (diretorio_base / storage_key).resolve()
        if diretorio_base not in caminho_arquivo.parents:
            raise HTTPException(status_code=404, detail="Arquivo do documento não encontrado.")
        if not caminho_arquivo.is_file():
            raise HTTPException(status_code=404, detail="Arquivo do documento não encontrado.")

        return caminho_arquivo, registro
