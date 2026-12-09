"""Endpoints FastAPI da bancada do Processamento técnico."""

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..auth.authorization import Permissao, exigir_permissao
from ..controllers.etapa_setor_controller import SituacaoFila
from ..controllers.processamento_controller import ProcessamentoController
from ..dependencies import (
    get_caso_etapa_provider,
    get_macroscopia_provider,
    get_processamento_provider,
    get_reception_provider,
)
from ..providers.interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface
from ..providers.interfaces.macroscopia_provider_interface import MacroscopiaProviderInterface
from ..providers.interfaces.processamento_provider_interface import ProcessamentoProviderInterface
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface
from ..resources.database import get_app_db_session
from ..schemas.macroscopia import RegistrarChegadaInput
from ..schemas.processamento import CasoProcessamentoInput, NovaLaminaInput
from .reception import _conflito_integridade, _ip_origem


router = APIRouter(
    prefix="/api/ap/processamento",
    tags=["Processamento"],
    dependencies=[Depends(auth_handler.decode_token)],
)


class _Dependencias:
    """Providers da bancada na mesma sessão da auditoria (uma transação por requisição)."""

    def __init__(
        self,
        casos: ReceptionProviderInterface = Depends(get_reception_provider),
        etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
        laminas: ProcessamentoProviderInterface = Depends(get_processamento_provider),
        macroscopia: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
        session: AsyncSession = Depends(get_app_db_session),
    ):
        self.session = session
        self.controller = ProcessamentoController(casos, etapas, session, laminas, macroscopia)


@router.get("/fila")
async def listar_fila(
    situacao: SituacaoFila = Query(default="TODAS"),
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.PROCESSAMENTO_REGISTRAR)),
    deps: _Dependencias = Depends(),
) -> list[dict[str, Any]]:
    """Fila do Processamento: urgentes no topo e, depois, a solicitação mais antiga."""
    return await deps.controller.listar_fila(situacao)


@router.post("/chegadas")
async def registrar_chegada(
    entrada: RegistrarChegadaInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.PROCESSAMENTO_REGISTRAR)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Assume o caso por leitura do código interno, do cassete, da lâmina ou da etiqueta AGHU."""
    try:
        return await deps.controller.registrar_chegada(entrada.codigo, usuario, _ip_origem(request))
    except IntegrityError as erro:
        await _conflito_integridade(deps.session, erro)


@router.get("/bancada")
async def obter_bancada(
    numero: str = Query(min_length=1, max_length=40, description="Número interno, ex.: HP-0001/26"),
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.PROCESSAMENTO_REGISTRAR)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Caso, dados da macro, cassetes e lâminas da bancada."""
    return await deps.controller.obter_bancada(numero)


@router.post("/laminas/sugeridas")
async def gerar_laminas_sugeridas(
    entrada: CasoProcessamentoInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.PROCESSAMENTO_REGISTRAR)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Uma H&E e uma lâmina por coloração especial para cada cassete ainda sem lâmina (idempotente)."""
    try:
        return await deps.controller.gerar_sugeridas(entrada.numero_interno, usuario, _ip_origem(request))
    except IntegrityError as erro:
        await _conflito_integridade(deps.session, erro)


@router.post("/laminas")
async def criar_lamina(
    entrada: NovaLaminaInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.PROCESSAMENTO_REGISTRAR)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Acrescenta uma lâmina ao cassete (nova lâmina ou coloração a mais)."""
    try:
        return await deps.controller.criar_lamina(entrada.model_dump(by_alias=True), usuario, _ip_origem(request))
    except IntegrityError as erro:
        await _conflito_integridade(deps.session, erro)


@router.delete("/laminas")
async def remover_lamina(
    request: Request,
    numero: str = Query(min_length=1, max_length=40, description="Número interno, ex.: HP-0001/26"),
    codigo: str = Query(min_length=1, max_length=80, description="Código interno da lâmina"),
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.PROCESSAMENTO_REGISTRAR)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Remoção lógica da lâmina antes da conclusão; depois dela, 409."""
    return await deps.controller.remover_lamina(numero, codigo, usuario, _ip_origem(request))


@router.post("/conclusao")
async def concluir(
    entrada: CasoProcessamentoInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.PROCESSAMENTO_CONCLUIR)),
    deps: _Dependencias = Depends(),
) -> dict[str, Any]:
    """Exige lâmina em todo cassete e encaminha o caso à Microscopia (EM_MICROSCOPIA)."""
    try:
        return await deps.controller.concluir(entrada.numero_interno, usuario, _ip_origem(request))
    except IntegrityError as erro:
        await _conflito_integridade(deps.session, erro)
