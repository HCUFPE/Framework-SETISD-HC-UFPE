"""Endpoints FastAPI da Microscopia (fila de trabalho, somente leitura)."""

from typing import Any

from fastapi import APIRouter, Depends

from ..auth.auth import auth_handler
from ..auth.authorization import Permissao, exigir_permissao
from ..controllers.microscopy_controller import MicroscopyController
from ..dependencies import get_reception_provider
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface


router = APIRouter(
    prefix="/api/ap/microscopia",
    tags=["Microscopia"],
    dependencies=[Depends(auth_handler.decode_token)],
)


@router.get("/fila")
async def listar_fila(
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MICROSCOPIA_CONSULTAR)),
    provider: ReceptionProviderInterface = Depends(get_reception_provider),
) -> list[dict[str, Any]]:
    """Lista os casos HP em microscopia, com urgentes primeiro e mais antigos na etapa antes."""
    return await MicroscopyController(provider).listar_fila()
