"""Endpoints FastAPI do Painel da Coordenação (somente leitura, sem dados do paciente)."""

from typing import Any

from fastapi import APIRouter, Depends

from ..auth.auth import auth_handler
from ..auth.authorization import Permissao, exigir_permissao
from ..controllers.painel_controller import PainelController
from ..dependencies import get_painel_provider
from ..providers.interfaces.painel_provider_interface import PainelProviderInterface


router = APIRouter(
    prefix="/api/ap/painel",
    tags=["Painel da Coordenação"],
    dependencies=[Depends(auth_handler.decode_token)],
)


@router.get("/resumo")
async def obter_resumo(
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.PAINEL_CONSULTAR)),
    provider: PainelProviderInterface = Depends(get_painel_provider),
) -> dict[str, Any]:
    """Totais do setor e andamento por etapa (ativos, urgentes, tempo médio e máximo na etapa)."""
    return await PainelController(provider).resumo()
