"""Rotas da Consulta e histórico (RF018, UC012). Só leitura; protegidas por padrão."""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Path, Query

from ..auth.auth import auth_handler
from ..controllers import consulta_controller
from ..dependencies import get_consulta_provider, get_solicitacao_provider
from ..providers.interfaces.consulta_provider_interface import ConsultaProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from .recebimento import STRATEGY

router = APIRouter(
    prefix="/api/consulta",
    tags=["Consulta e histórico"],
    dependencies=[Depends(auth_handler.decode_token)],
)


@router.get("/exames", response_model=dict)
async def buscar_exames(
    termo: Optional[str] = Query(default=None, max_length=80),
    consulta_provider: ConsultaProviderInterface = Depends(get_consulta_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Dict[str, Any]:
    """
    Busca pelo nº interno, código de barras, nº da solicitação, prontuário ou nome.
    Sem termo, devolve a lista inicial com os exames recebidos mais recentes.
    """
    if not (termo or "").strip():
        return await consulta_controller.listar_recentes(consulta_provider)
    return await consulta_controller.buscar_exames(termo, consulta_provider, solicitacao_provider)


@router.get("/exames/{exame_id}", response_model=dict)
async def obter_exame(
    exame_id: int = Path(ge=1),
    consulta_provider: ConsultaProviderInterface = Depends(get_consulta_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Dict[str, Any]:
    """Resumo, árvore frasco → blocos → lâminas, vínculos e histórico de movimentações."""
    return await consulta_controller.obter_exame(exame_id, consulta_provider, solicitacao_provider)
