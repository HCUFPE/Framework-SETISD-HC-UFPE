"""Rotas da relação de rejeitadas e não conformidades (RF011, RF019, UC013). Só leitura."""
from datetime import date
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from ..auth.auth import auth_handler
from ..controllers import nao_conformidade_controller
from ..dependencies import get_nao_conformidade_provider, get_solicitacao_provider
from ..providers.interfaces.nao_conformidade_provider_interface import NaoConformidadeProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from .recebimento import STRATEGY

router = APIRouter(
    prefix="/api/nao-conformidades",
    tags=["Rejeitadas e não conformidades"],
    dependencies=[Depends(auth_handler.decode_token)],
)

FiltroSituacao = Literal["PENDENTE", "RESOLVIDA"]


@router.get("", response_model=dict)
async def listar(
    de: Optional[date] = Query(default=None),
    ate: Optional[date] = Query(default=None),
    motivo_id: Optional[int] = Query(default=None, ge=1),
    origem: Optional[str] = Query(default=None, max_length=200),
    situacao: Optional[FiltroSituacao] = Query(default=None),
    provider: NaoConformidadeProviderInterface = Depends(get_nao_conformidade_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Dict[str, Any]:
    """Relação do período (padrão: últimos 7 dias), com os cards de resumo."""
    return await nao_conformidade_controller.listar(
        de, ate, motivo_id, origem, situacao, provider, solicitacao_provider
    )


@router.get("/exportar")
async def exportar_csv(
    de: Optional[date] = Query(default=None),
    ate: Optional[date] = Query(default=None),
    motivo_id: Optional[int] = Query(default=None, ge=1),
    origem: Optional[str] = Query(default=None, max_length=200),
    situacao: Optional[FiltroSituacao] = Query(default=None),
    provider: NaoConformidadeProviderInterface = Depends(get_nao_conformidade_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Response:
    """Mesma relação, com os mesmos filtros, em CSV."""
    conteudo, nome = await nao_conformidade_controller.exportar_csv(
        de, ate, motivo_id, origem, situacao, provider, solicitacao_provider
    )
    return Response(
        content=conteudo.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )
