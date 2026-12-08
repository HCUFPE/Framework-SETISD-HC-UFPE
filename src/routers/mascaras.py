"""Endpoints FastAPI do cadastro de máscaras de texto e da consulta pela bancada."""

from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..auth.authorization import Permissao, exigir_permissao
from ..controllers.mascara_controller import MascaraController
from ..dependencies import get_mascara_provider
from ..providers.interfaces.mascara_provider_interface import MascaraProviderInterface
from ..resources.database import get_app_db_session
from ..schemas.mascara import MascaraInput, SituacaoMascaraInput
from .reception import _ip_origem


router = APIRouter(prefix="/api/ap", tags=["Máscaras de texto"], dependencies=[Depends(auth_handler.decode_token)])


def _controller(
    provider: MascaraProviderInterface = Depends(get_mascara_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> MascaraController:
    return MascaraController(provider, session)


@router.get("/mascaras")
async def listar_mascaras(
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MASCARAS_GERENCIAR)),
    controller: MascaraController = Depends(_controller),
) -> list[dict[str, Any]]:
    """Cadastro completo, inclusive as desativadas."""
    return await controller.listar(somente_ativas=False)


@router.post("/mascaras", status_code=201)
async def criar_mascara(
    entrada: MascaraInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MASCARAS_GERENCIAR)),
    controller: MascaraController = Depends(_controller),
) -> dict[str, Any]:
    return await controller.criar(entrada.model_dump(by_alias=True), usuario, _ip_origem(request))


@router.put("/mascaras/{mascara_id}")
async def atualizar_mascara(
    mascara_id: int,
    entrada: MascaraInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MASCARAS_GERENCIAR)),
    controller: MascaraController = Depends(_controller),
) -> dict[str, Any]:
    """Editar a máscara nunca altera registros que já a usaram (o texto foi copiado)."""
    return await controller.atualizar(mascara_id, entrada.model_dump(by_alias=True), usuario, _ip_origem(request))


@router.patch("/mascaras/{mascara_id}/situacao")
async def alterar_situacao_mascara(
    mascara_id: int,
    entrada: SituacaoMascaraInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MASCARAS_GERENCIAR)),
    controller: MascaraController = Depends(_controller),
) -> dict[str, Any]:
    """Desativa (ou reativa); não há exclusão física."""
    return await controller.alterar_situacao(mascara_id, entrada.ativo, usuario, _ip_origem(request))


@router.get("/macroscopia/mascaras")
async def listar_mascaras_da_bancada(
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    controller: MascaraController = Depends(_controller),
) -> list[dict[str, Any]]:
    """Máscaras ativas para o seletor de cada amostra."""
    return await controller.listar(somente_ativas=True)
