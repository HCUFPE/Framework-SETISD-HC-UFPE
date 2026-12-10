"""Endpoints FastAPI do módulo genérico de documentos clínicos (`/api/ap/documentos`)."""

from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import FileResponse

from ..auth.auth import auth_handler
from ..auth.authorization import Permissao, exigir_permissao
from ..controllers.documento_controller import DocumentoController
from ..dependencies import get_documento_provider
from ..providers.interfaces.documento_provider_interface import DocumentoProviderInterface


NO_STORE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "Pragma": "no-cache",
}

router = APIRouter(
    prefix="/api/ap/documentos",
    tags=["Documentos clínicos"],
    dependencies=[Depends(auth_handler.decode_token)],
)


def _controller(
    provider: DocumentoProviderInterface = Depends(get_documento_provider),
) -> DocumentoController:
    """Monta controller do módulo de documentos."""
    return DocumentoController(provider)


@router.get("")
async def listar_documentos(
    response: Response,
    caso: str | None = Query(default=None),
    caso_numero: str | None = Query(default=None, alias="casoNumero"),
    rodada_ihq_id: int | None = Query(default=None, alias="rodadaIhqId"),
    solicitacao_complementar_id: int | None = Query(
        default=None, alias="solicitacaoComplementarId"
    ),
    caso_etapa_id: int | None = Query(default=None, alias="casoEtapaId"),
    tipo_documento: str | None = Query(default=None, alias="tipoDocumento"),
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.DOCUMENTOS_CONSULTAR)),
    controller: DocumentoController = Depends(_controller),
) -> list[dict[str, Any]]:
    """Lista metadados de documentos ativos anexados a casos, rodadas ou etapas."""
    response.headers.update(NO_STORE_HEADERS)
    return await controller.listar(
        caso_numero=caso_numero or caso,
        rodada_ihq_id=rodada_ihq_id,
        solicitacao_complementar_id=solicitacao_complementar_id,
        caso_etapa_id=caso_etapa_id,
        tipo_documento=tipo_documento,
    )


@router.get("/{documento_id}")
async def obter_documento(
    documento_id: int,
    response: Response,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.DOCUMENTOS_CONSULTAR)),
    controller: DocumentoController = Depends(_controller),
) -> dict[str, Any]:
    """Consulta metadados de um documento ativo pelo seu identificador."""
    response.headers.update(NO_STORE_HEADERS)
    return await controller.buscar(documento_id)


@router.get("/{documento_id}/download")
async def baixar_documento(
    documento_id: int,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.DOCUMENTOS_CONSULTAR)),
    controller: DocumentoController = Depends(_controller),
) -> FileResponse:
    """Baixa o arquivo binário de um documento ativo com cabeçalho `Cache-Control: no-store`."""
    caminho_arquivo, registro = await controller.resolver_download(documento_id)
    return FileResponse(
        path=caminho_arquivo,
        media_type=registro["mimeType"],
        filename=registro["nomeArquivo"],
        content_disposition_type="inline",
        headers=dict(NO_STORE_HEADERS),
    )
