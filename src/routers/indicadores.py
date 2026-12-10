"""Rotas dos Indicadores e urgências (RF019, RF020, RF030). Só leitura, visível a todos os perfis."""
from typing import Any, Dict

from fastapi import APIRouter, Depends

from ..auth.auth import auth_handler
from ..controllers import indicadores_controller
from ..dependencies import get_indicadores_provider, get_recebimento_provider, get_solicitacao_provider
from ..providers.interfaces.indicadores_provider_interface import IndicadoresProviderInterface
from ..providers.interfaces.recebimento_provider_interface import RecebimentoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from .recebimento import STRATEGY

router = APIRouter(
    prefix="/api/indicadores",
    tags=["Indicadores e urgências"],
    dependencies=[Depends(auth_handler.decode_token)],
)


@router.get("", response_model=dict)
async def obter_painel(
    provider: IndicadoresProviderInterface = Depends(get_indicadores_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> Dict[str, Any]:
    """Alertas de congelação, cards do mês, painel de urgências e exames por etapa."""
    return await indicadores_controller.obter_painel(provider, solicitacao_provider, recebimento_provider)
