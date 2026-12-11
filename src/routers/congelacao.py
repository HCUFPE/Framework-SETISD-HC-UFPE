"""Rotas da Congelação (RF020, RF024, UC014): fila própria do CO, laudo copiado e conclusão."""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Path, Request
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..controllers import congelacao_controller
from ..dependencies import get_congelacao_provider, get_solicitacao_provider
from ..providers.interfaces.congelacao_provider_interface import CongelacaoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from ..resources.database import get_app_db_session
from .recebimento import STRATEGY, _ip_de_origem, _usuario_do_token

router = APIRouter(
    prefix="/api/congelacao",
    tags=["Congelação"],
    dependencies=[Depends(auth_handler.decode_token)],
)


class CongelacaoEntrada(BaseModel):
    """Dados da aba "Congela" informados no sistema. Só os campos enviados são alterados."""

    residente_id: Optional[str] = Field(default=None, max_length=100)
    patologista_id: Optional[str] = Field(default=None, max_length=100)
    qtde_laminas: Optional[StrictInt] = Field(default=None, ge=1, le=999)
    laudo_texto: Optional[str] = Field(default=None, max_length=20000)


class LaudoRegistradoEntrada(BaseModel):
    """Marcação de que o laudo foi colado no AGHU pelo usuário."""

    registrado: StrictBool


@router.get("/fila", response_model=List[dict])
async def listar_fila(
    provider: CongelacaoProviderInterface = Depends(get_congelacao_provider),
) -> List[Dict[str, Any]]:
    """Fila da Congelação: os CO ainda não concluídos, todos urgentes."""
    return await congelacao_controller.listar_fila(provider)


@router.get("/exames/{exame_id}", response_model=dict)
async def obter_congelacao(
    exame_id: int = Path(ge=1),
    provider: CongelacaoProviderInterface = Depends(get_congelacao_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Dict[str, Any]:
    """Dados do CO, com os dados do AGHU lidos na hora e só para leitura."""
    return await congelacao_controller.obter_congelacao(exame_id, provider, solicitacao_provider)


@router.put("/exames/{exame_id}", response_model=dict)
async def atualizar_congelacao(
    entrada: CongelacaoEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: CongelacaoProviderInterface = Depends(get_congelacao_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Grava residente, patologista, quantidade de lâminas e laudo."""
    return await congelacao_controller.atualizar_congelacao(
        exame_id,
        entrada.model_dump(exclude_unset=True),
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        db,
    )


@router.put("/exames/{exame_id}/laudo-registrado-aghu", response_model=dict)
async def marcar_laudo_registrado(
    entrada: LaudoRegistradoEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: CongelacaoProviderInterface = Depends(get_congelacao_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Marca ou desmarca "laudo registrado no AGHU". O sistema não escreve no AGHU."""
    return await congelacao_controller.marcar_laudo_registrado(
        exame_id, entrada.registrado, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.post("/exames/{exame_id}/conclusao", response_model=dict)
async def concluir_congelacao(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: CongelacaoProviderInterface = Depends(get_congelacao_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Conclui a congelação: o CO sai da fila e segue para o Arquivo."""
    return await congelacao_controller.concluir_congelacao(
        exame_id, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )
