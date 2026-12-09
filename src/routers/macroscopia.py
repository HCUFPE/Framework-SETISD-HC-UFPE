"""Endpoints FastAPI da bancada de Macroscopia."""

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..auth.authorization import Permissao, exigir_permissao
from ..controllers.macroscopia_controller import MacroscopiaController, SituacaoFila
from ..dependencies import get_caso_etapa_provider, get_macroscopia_provider, get_reception_provider
from ..providers.interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface
from ..providers.interfaces.macroscopia_provider_interface import MacroscopiaProviderInterface
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface
from ..resources.database import get_app_db_session
from ..schemas.macroscopia import (
    AlterarCasseteInput,
    ClivagemPorAmostraInput,
    CorrecaoLaudoInput,
    ConcluirMacroscopiaInput,
    NaoConformidadeMacroscopiaInput,
    NovoCasseteInput,
    RegistrarChegadaInput,
    RegistroMacroscopiaInput,
    RevisaoPecaInput,
)
from .reception import _conflito_integridade, _ip_origem


router = APIRouter(
    prefix="/api/ap/macroscopia",
    tags=["Macroscopia"],
    dependencies=[Depends(auth_handler.decode_token)],
)


def _controller(
    casos: ReceptionProviderInterface,
    etapas: CasoEtapaProviderInterface,
    session: AsyncSession,
    registros: MacroscopiaProviderInterface | None = None,
) -> MacroscopiaController:
    """Monta o controller sobre a mesma sessão dos providers e da auditoria."""
    return MacroscopiaController(casos, etapas, session, registros)


@router.get("/fila")
async def listar_fila(
    situacao: SituacaoFila = Query(default="TODAS"),
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> list[dict[str, Any]]:
    """Fila da bancada: urgentes no topo e, depois, a solicitação mais antiga."""
    return await _controller(casos, etapas, session).listar_fila(situacao)


@router.post("/chegadas")
async def registrar_chegada(
    entrada: RegistrarChegadaInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Assume o caso na bancada por leitura do código interno, do item ou da etiqueta AGHU."""
    try:
        return await _controller(casos, etapas, session).registrar_chegada(
            entrada.codigo, usuario, _ip_origem(request)
        )
    except IntegrityError as erro:
        await _conflito_integridade(session, erro)


@router.get("/registro")
async def obter_registro(
    numero: str = Query(min_length=1, max_length=40, description="Número interno, ex.: HP-0001/26"),
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Caso, amostras e registro da bancada (rascunho em andamento ou último concluído)."""
    return await _controller(casos, etapas, session, registros).obter_registro(numero)


@router.put("/registro")
async def salvar_rascunho(
    entrada: RegistroMacroscopiaInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Salva o rascunho com controle otimista de versão (409 se outra pessoa gravou antes)."""
    try:
        return await _controller(casos, etapas, session, registros).salvar_rascunho(
            entrada.model_dump(by_alias=True), usuario, _ip_origem(request)
        )
    except IntegrityError as erro:
        await _conflito_integridade(session, erro)


@router.post("/conclusao")
async def concluir(
    entrada: ConcluirMacroscopiaInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_CONCLUIR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Conclui a macroscopia, grava o laudo e encaminha o caso à próxima etapa do fluxo."""
    try:
        return await _controller(casos, etapas, session, registros).concluir(
            entrada.model_dump(by_alias=True), usuario, _ip_origem(request)
        )
    except IntegrityError as erro:
        await _conflito_integridade(session, erro)



# --- Clivagem em cassetes (M5) -----------------------------------------------------------
# O número interno tem barra (HP-0001/26), por isso vai no corpo ou na query, como no registro.


@router.post("/cassetes")
async def criar_cassete(
    entrada: NovoCasseteInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Cria um cassete sob a amostra; sem rótulo, recebe a próxima letra do caso."""
    try:
        return await _controller(casos, etapas, session, registros).criar_cassete(
            entrada.model_dump(by_alias=True), usuario, _ip_origem(request)
        )
    except IntegrityError as erro:
        await _conflito_integridade(session, erro)


@router.put("/cassetes")
async def alterar_cassete(
    entrada: AlterarCasseteInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Altera rótulo, fragmentos, descrição e colorações enquanto a macroscopia está em andamento."""
    return await _controller(casos, etapas, session, registros).alterar_cassete(
        entrada.model_dump(by_alias=True), usuario, _ip_origem(request)
    )


@router.delete("/cassetes")
async def remover_cassete(
    request: Request,
    numero: str = Query(min_length=1, max_length=40, description="Número interno, ex.: HP-0001/26"),
    codigo: str = Query(min_length=1, max_length=80, description="Código interno do cassete"),
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Remoção lógica do cassete antes da conclusão; depois dela, 409."""
    return await _controller(casos, etapas, session, registros).remover_cassete(
        numero, codigo, usuario, _ip_origem(request)
    )


@router.post("/cassetes/por-amostra")
async def um_cassete_por_amostra(
    entrada: ClivagemPorAmostraInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Atalho: um cassete para cada amostra ainda sem cassete."""
    try:
        return await _controller(casos, etapas, session, registros).um_cassete_por_amostra(
            entrada.numero_interno, usuario, _ip_origem(request)
        )
    except IntegrityError as erro:
        await _conflito_integridade(session, erro)


@router.post("/nao-conformidades")
async def registrar_nao_conformidade(
    entrada: NaoConformidadeMacroscopiaInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_REGISTRAR)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Devolve à Recepção (macro ainda não salvou no AGHU) ou cancela o exame (já salvou)."""
    try:
        return await _controller(casos, etapas, session, registros).registrar_nao_conformidade(
            entrada.model_dump(by_alias=True), usuario, _ip_origem(request)
        )
    except IntegrityError as erro:
        await _conflito_integridade(session, erro)


@router.post("/revisoes-peca")
async def solicitar_revisao_peca(
    entrada: RevisaoPecaInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_SOLICITAR_REVISAO)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Retorno técnico da Microscopia: o caso volta à fila da Macroscopia com o selo “Revisão da peça”."""
    try:
        return await _controller(casos, etapas, session, registros).solicitar_revisao_peca(
            entrada.model_dump(by_alias=True), usuario, _ip_origem(request)
        )
    except IntegrityError as erro:
        await _conflito_integridade(session, erro)


@router.post("/laudo/versoes")
async def corrigir_laudo(
    entrada: CorrecaoLaudoInput,
    request: Request,
    usuario: dict[str, Any] = Depends(exigir_permissao(Permissao.MACROSCOPIA_CORRIGIR_LAUDO)),
    casos: ReceptionProviderInterface = Depends(get_reception_provider),
    etapas: CasoEtapaProviderInterface = Depends(get_caso_etapa_provider),
    registros: MacroscopiaProviderInterface = Depends(get_macroscopia_provider),
    session: AsyncSession = Depends(get_app_db_session),
) -> dict[str, Any]:
    """Corrige o laudo macroscópico: nova versão vigente; a anterior fica substituída e consultável."""
    try:
        return await _controller(casos, etapas, session, registros).corrigir_laudo(
            entrada.model_dump(by_alias=True), usuario, _ip_origem(request)
        )
    except IntegrityError as erro:
        await _conflito_integridade(session, erro)
