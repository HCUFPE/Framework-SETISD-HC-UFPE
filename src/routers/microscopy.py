"""Endpoints FastAPI da Microscopia: fila, parecer preliminar e revisão do patologista."""

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..auth.authorization import Permissao, exigir_permissao
from ..controllers.microscopy_controller import MicroscopyController
from ..controllers.parecer_controller import ParecerController
from ..dependencies import get_caso_etapa_provider, get_parecer_provider, get_reception_provider
from ..providers.interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface
from ..providers.interfaces.parecer_provider_interface import ParecerProviderInterface
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface
from ..resources.database import get_app_db_session
from ..schemas.microscopia import (
    CasoParecerInput,
    DevolucaoParecerInput,
    ParecerEnvioInput,
    ParecerRascunhoInput,
)
from .reception import _conflito_integridade, _ip_origem


router = APIRouter(
    prefix="/api/ap/microscopia",
    tags=["Microscopia"],
    dependencies=[Depends(auth_handler.decode_token)],
)


class _Dependencias:
    """Providers do parecer na mesma sessão da auditoria (uma transação por requisição)."""

    def __init__(
        self,
        casos: ReceptionProviderInterface = Depends(get_reception_provider),
        etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
        pareceres: ParecerProviderInterface = Depends(get_parecer_provider),
        session: AsyncSession = Depends(get_app_db_session),
    ):
        self.session = session
        self.controller = ParecerController(casos, etapas, pareceres, session)


@router.get("/fila")
async def listar_fila(
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MICROSCOPIA_CONSULTAR)),
    provider: ReceptionProviderInterface = Depends(get_reception_provider),
) -> list[dict[str, Any]]:
    """Lista os casos HP em microscopia, com urgentes primeiro e mais antigos na etapa antes."""
    return await MicroscopyController(provider).listar_fila()


@router.get("/parecer")
async def obter_parecer(
    numero: str = Query(min_length=1, max_length=40, description="Número interno, ex.: HP-0001/26"),
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MICROSCOPIA_CONSULTAR)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Parecer atual do caso (rascunho recuperável) e histórico de versões."""
    return await deps.controller.obter(numero)


@router.put("/parecer")
async def salvar_rascunho(
    entrada: ParecerRascunhoInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MICROSCOPIA_REGISTRAR_PARECER)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Salva o rascunho do parecer, mesmo vazio ou incompleto."""
    try:
        return await deps.controller.salvar_rascunho(entrada.numero_interno, entrada.texto, usuario, _ip_origem(request))
    except IntegrityError as erro:
        await _conflito_integridade(deps.session, erro)


@router.post("/parecer/envio")
async def enviar_parecer(
    entrada: ParecerEnvioInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MICROSCOPIA_REGISTRAR_PARECER)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Envia o parecer completo à revisão (AGUARDANDO_APROVACAO)."""
    try:
        return await deps.controller.enviar(entrada.numero_interno, entrada.texto, usuario, _ip_origem(request))
    except IntegrityError as erro:
        await _conflito_integridade(deps.session, erro)


@router.get("/aprovacao/fila")
async def listar_fila_aprovacao(
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MICROSCOPIA_REVISAR_PARECER)),
    provider: ReceptionProviderInterface = Depends(get_reception_provider),
) -> list[dict[str, Any]]:
    """Casos HP com parecer aguardando revisão: urgentes primeiro, depois os mais antigos."""
    return await MicroscopyController(provider).listar_fila_aprovacao()


@router.post("/parecer/devolucao")
async def devolver_parecer(
    entrada: DevolucaoParecerInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MICROSCOPIA_REVISAR_PARECER)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Devolve o parecer ao residente com motivo obrigatório; o caso volta à Microscopia."""
    try:
        return await deps.controller.devolver(entrada.numero_interno, entrada.motivo, usuario, _ip_origem(request))
    except IntegrityError as erro:
        await _conflito_integridade(deps.session, erro)


@router.post("/parecer/aprovacao")
async def aprovar_parecer(
    entrada: CasoParecerInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MICROSCOPIA_REVISAR_PARECER)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Aprova o parecer e conclui o caso (LAUDO_CONCLUIDO, Arquivo aberto); não libera no AGHU."""
    try:
        return await deps.controller.aprovar(entrada.numero_interno, usuario, _ip_origem(request))
    except IntegrityError as erro:
        await _conflito_integridade(deps.session, erro)
