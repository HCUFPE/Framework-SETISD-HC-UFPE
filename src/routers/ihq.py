"""Rotas da Imuno-histoquímica (RF013, UC017): fila e rotina técnica de anticorpos."""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Path, Request
from pydantic import BaseModel, Field, StrictInt
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..controllers import ihq_controller
from ..dependencies import get_ihq_provider, get_solicitacao_provider
from ..providers.interfaces.ihq_provider_interface import IhqProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from ..resources.database import get_app_db_session
from .recebimento import STRATEGY, _ip_de_origem, _usuario_do_token

router = APIRouter(
    prefix="/api/ihq",
    tags=["Imuno-histoquímica (IHQ)"],
    dependencies=[Depends(auth_handler.decode_token)],
)


class BlocoRodadaEntrada(BaseModel):
    cassete_id: Optional[StrictInt] = Field(default=None, ge=1)
    identificacao: Optional[str] = Field(default=None, max_length=80)


class RodadaIhqEntrada(BaseModel):
    blocos: Optional[List[BlocoRodadaEntrada]] = None
    anticorpo_ids: Optional[List[StrictInt]] = None
    tecnico_id: Optional[str] = Field(default=None, max_length=100)
    qtde_laminas: Optional[StrictInt] = Field(default=None, ge=1, le=999)


@router.get("/anticorpos", response_model=List[dict])
async def listar_anticorpos(
    provider: IhqProviderInterface = Depends(get_ihq_provider),
) -> List[Dict[str, Any]]:
    """Lista os anticorpos ativos da lista fechada."""
    return await ihq_controller.listar_anticorpos(provider)


@router.get("/fila", response_model=dict)
async def listar_fila(
    provider: IhqProviderInterface = Depends(get_ihq_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Fila da IHQ: exames a receber e exames em rotina técnica."""
    return await ihq_controller.listar_fila(provider, db)


@router.post("/fila/confirmar-chegada/{exame_id}", response_model=dict)
async def confirmar_chegada(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: IhqProviderInterface = Depends(get_ihq_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Confirma a chegada do exame IHQ no setor."""
    return await ihq_controller.confirmar_chegada(
        exame_id, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.get("/exames/{exame_id}", response_model=dict)
async def obter_detalhe(
    exame_id: int = Path(ge=1),
    provider: IhqProviderInterface = Depends(get_ihq_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Dict[str, Any]:
    """Detalhe do exame na rotina técnica da IHQ."""
    return await ihq_controller.obter_detalhe(exame_id, provider, solicitacao_provider)


@router.put("/exames/{exame_id}/rodada", response_model=dict)
async def salvar_rodada(
    entrada: RodadaIhqEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: IhqProviderInterface = Depends(get_ihq_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Salva blocos do HP, anticorpos, técnico responsável e quantidade de lâminas da rodada."""
    return await ihq_controller.salvar_rodada(
        exame_id,
        entrada.model_dump(exclude_unset=True),
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        solicitacao_provider,
        db,
    )


@router.post("/exames/{exame_id}/concluir", response_model=dict)
async def concluir_rodada(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: IhqProviderInterface = Depends(get_ihq_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Marca lâminas prontas e encaminha o exame IHQ à fila da Microscopia."""
    return await ihq_controller.concluir_rodada(
        exame_id,
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        solicitacao_provider,
        db,
    )
