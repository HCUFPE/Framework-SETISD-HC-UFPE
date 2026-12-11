"""Rotas do estorno do recebimento e do cancelamento do exame (UC004, UC010)."""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Path, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..controllers import estorno_cancelamento_controller
from ..dependencies import get_estorno_cancelamento_provider, get_solicitacao_provider
from ..providers.interfaces.estorno_cancelamento_provider_interface import EstornoCancelamentoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from ..resources.database import get_app_db_session
from .recebimento import STRATEGY, _ip_de_origem, _usuario_do_token

router = APIRouter(
    prefix="/api/recebimento/exames",
    tags=["Estorno e cancelamento"],
    dependencies=[Depends(auth_handler.decode_token)],
)

ExameId = Path(ge=1)


class MotivoEntrada(BaseModel):
    """Motivo da lista e observação."""

    motivo_id: int = Field(ge=1)
    observacao: Optional[str] = Field(default=None, max_length=1000)


@router.get("/{exame_id}/estorno-cancelamento", response_model=dict)
async def obter_tela(
    exame_id: int = ExameId,
    provider: EstornoCancelamentoProviderInterface = Depends(get_estorno_cancelamento_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Dict[str, Any]:
    """Dados do exame, trilha das etapas, se o estorno é possível e os motivos."""
    return await estorno_cancelamento_controller.obter_tela(exame_id, provider, solicitacao_provider)


@router.post("/{exame_id}/estorno", response_model=dict)
async def estornar(
    entrada: MotivoEntrada,
    request: Request,
    exame_id: int = ExameId,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: EstornoCancelamentoProviderInterface = Depends(get_estorno_cancelamento_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Estorna o recebimento do exame."""
    return await estorno_cancelamento_controller.estornar(
        exame_id, entrada.motivo_id, entrada.observacao, _usuario_do_token(token), _ip_de_origem(request), provider, db
    )


@router.post("/{exame_id}/cancelamento", response_model=dict)
async def cancelar(
    entrada: MotivoEntrada,
    request: Request,
    exame_id: int = ExameId,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: EstornoCancelamentoProviderInterface = Depends(get_estorno_cancelamento_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Cancela o exame."""
    return await estorno_cancelamento_controller.cancelar(
        exame_id, entrada.motivo_id, entrada.observacao, _usuario_do_token(token), _ip_de_origem(request), provider, db
    )
