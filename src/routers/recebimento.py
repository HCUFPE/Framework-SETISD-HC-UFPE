from datetime import date
from typing import Annotated, Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..controllers import recebimento_controller
from ..dependencies import get_recebimento_provider, get_solicitacao_provider
from ..providers.interfaces.recebimento_provider_interface import RecebimentoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import (
    COLUNAS_ORDENAVEIS,
    SolicitacaoProviderInterface,
)
from ..resources.database import get_app_db_session
from ..auth.auth import require_permission
# troca dependencies=[Depends(auth_handler.decode_token)]
dependencies=[Depends(require_permission("recebimento.criar", "recebimento.listar"))]

# --- PONTO ÚNICO DE CONFIGURAÇÃO PARA ESTE ROTEADOR ---
# Para ler direto do AGHU, altere esta linha para "postgres".
STRATEGY = "csv"
# ----------------------------------------------------

router = APIRouter(
    prefix="/api/recebimento",
    tags=["Recebimento de Amostras"],
    dependencies=[Depends(auth_handler.decode_token)],
)

CodigoSolicitacao = Annotated[str, Path(min_length=1, max_length=60, pattern=r"^[\w\-. ]+$")]
TipoExame = Literal["HP", "CO", "IHQ", "CG", "CCV"]


class Checklist(BaseModel):
    """Checklist único do exame (RF004)."""

    sigla_confere: StrictBool = False
    descricao_confere: StrictBool = False
    recipientes_confere: StrictBool = False


class DescricaoInformada(BaseModel):
    """Material do frasco informado quando o AGHU vem sem descrição (sigla CITO)."""

    numero_amostra: StrictInt = Field(ge=1)
    descricao: str = Field(max_length=200)


class ExameAReceber(BaseModel):
    """Um exame (tipo) da solicitação a receber inteiro, com todas as suas amostras."""

    tipo: TipoExame
    checklist: Optional[Checklist] = None
    urgente: StrictBool = False
    quantidade_pecas: Optional[StrictInt] = Field(default=None, ge=1)
    procedimento_id: Optional[StrictInt] = None
    referencia_hp: Optional[str] = Field(default=None, max_length=30)
    descricoes: List[DescricaoInformada] = Field(default_factory=list)
    # Só para a origem Paciente Externo (RF006, RF022); o controller recusa nas demais.
    caminho_externo: Optional[Literal["FRASCO", "REVISAO", "IHQ_EXTERNA"]] = None
    etapas_realizadas_fora: List[Literal["MACROSCOPIA", "PROCESSAMENTO"]] = Field(default_factory=list)
    referencia_externa: Optional[str] = Field(default=None, max_length=200)
    numero_cmce: Optional[str] = Field(default=None, max_length=30)


class RecebimentoEntrada(BaseModel):
    """Corpo do recebimento: os exames escolhidos da solicitação."""

    exames: List[ExameAReceber] = Field(min_length=1)


class NaoConformidadeEntrada(BaseModel):
    """Corpo da não conformidade de uma solicitação do AGHU."""

    motivo_id: StrictInt
    detalhamento: Optional[str] = Field(default=None, max_length=2000)
    numero_cmce: Optional[str] = Field(default=None, max_length=30)
    medico_solicitante: Optional[str] = Field(default=None, max_length=200)


class NaoConformidadeSemSolicitacaoEntrada(NaoConformidadeEntrada):
    """Corpo da ocorrência de material sem solicitação ou sem etiqueta do AGHU."""

    identificacao_material: str = Field(min_length=1, max_length=1000)
    tipo_exame: Optional[TipoExame] = None


class ImpressaoEntrada(BaseModel):
    """Impressão de etiquetas (todas ou a de uma amostra) ou da ficha de trabalho."""

    tipo: Literal["ETIQUETA", "FICHA"]
    numero_amostra: Optional[StrictInt] = Field(default=None, ge=1)


def _usuario_do_token(payload: Dict[str, Any]) -> str:
    """Retorna o login do usuário a partir do token; responde 401 se ele não vier no token."""
    usuario = payload.get("sub")
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sem identificação do usuário.",
        )
    return usuario


def _ip_de_origem(request: Request) -> Optional[str]:
    """Retorna o IP de origem da requisição."""
    return request.client.host if request.client else None


@router.get("/motivos-nao-conformidade", response_model=List[dict])
async def listar_motivos(
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> List[Dict[str, Any]]:
    """Lista os motivos de não conformidade ativos."""
    return await recebimento_controller.listar_motivos(recebimento_provider)


@router.get("/procedimentos-hp", response_model=List[dict])
async def listar_procedimentos_hp(
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> List[Dict[str, Any]]:
    """Lista os procedimentos de HP ativos."""
    return await recebimento_controller.listar_procedimentos_hp(recebimento_provider)


@router.get("/solicitacoes", response_model=dict)
async def listar_solicitacoes(
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=10, ge=1, le=100),
    somente_recebiveis: bool = Query(default=True),
    ordenar_por: Optional[str] = Query(default=None, pattern=f"^({'|'.join(COLUNAS_ORDENAVEIS)})$"),
    direcao: str = Query(default="asc", pattern="^(asc|desc)$"),
    filtro_codigo: Optional[str] = Query(default=None, max_length=30),
    filtro_data: Optional[date] = Query(default=None),
    filtro_paciente: Optional[str] = Query(default=None, max_length=80),
    filtro_prontuario: Optional[str] = Query(default=None, max_length=30),
    filtro_origem: Optional[str] = Query(default=None, max_length=80),
    filtro_clinica: Optional[str] = Query(default=None, max_length=80),
    filtro_bancada: Optional[str] = Query(default=None, max_length=10),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> Dict[str, Any]:
    """
    Lista as solicitações do AGHU com paginação: Congelação ainda não recebida primeiro e,
    depois, da mais antiga para a mais recente (UC001). `ordenar_por` troca a ordem padrão.
    """
    return await recebimento_controller.listar_solicitacoes(
        pagina,
        por_pagina,
        somente_recebiveis,
        solicitacao_provider,
        recebimento_provider,
        filtros={
            "codigo": filtro_codigo,
            "data": filtro_data.isoformat() if filtro_data else None,
            "paciente": filtro_paciente,
            "prontuario": filtro_prontuario,
            "origem": filtro_origem,
            "clinica": filtro_clinica,
            "bancada": filtro_bancada,
        },
        ordenar_por=ordenar_por,
        direcao=direcao,
    )


@router.get("/busca", response_model=dict)
async def buscar_por_codigo(
    codigo: str = Query(min_length=1, max_length=60, pattern=r"^[\w\-./ ]+$"),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> Dict[str, Any]:
    """
    Abre a conferência pelo código lido ou digitado: etiqueta do AGHU (código da solicitação,
    com ou sem a amostra) ou etiqueta interna (nº interno, ex.: HP-0001/26-2).
    """
    return await recebimento_controller.obter_solicitacao(
        codigo, solicitacao_provider, recebimento_provider
    )


@router.get("/solicitacoes/{codigo}", response_model=dict)
async def obter_solicitacao(
    codigo: CodigoSolicitacao,
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> Dict[str, Any]:
    """Busca a solicitação pelo código lido ou digitado e retorna os dados para a conferência."""
    return await recebimento_controller.obter_solicitacao(
        codigo, solicitacao_provider, recebimento_provider
    )


@router.post(
    "/solicitacoes/{codigo}/recebimentos",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
async def receber_exames(
    codigo: CodigoSolicitacao,
    entrada: RecebimentoEntrada,
    request: Request,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Recebe os exames escolhidos, cada um inteiro, e gera o nº interno de cada um."""
    return await recebimento_controller.receber_exames(
        codigo=codigo,
        pedidos=[exame.model_dump() for exame in entrada.exames],
        usuario=_usuario_do_token(token),
        ip_origem=_ip_de_origem(request),
        solicitacao_provider=solicitacao_provider,
        recebimento_provider=recebimento_provider,
        db=db,
    )


@router.post(
    "/solicitacoes/{codigo}/nao-conformidades",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
async def registrar_nao_conformidade(
    codigo: CodigoSolicitacao,
    entrada: NaoConformidadeEntrada,
    request: Request,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Registra a não conformidade e devolve à origem os exames ainda não recebidos."""
    return await recebimento_controller.registrar_nao_conformidade(
        codigo=codigo,
        motivo_id=entrada.motivo_id,
        detalhamento=entrada.detalhamento,
        numero_cmce=entrada.numero_cmce,
        medico_solicitante=entrada.medico_solicitante,
        usuario=_usuario_do_token(token),
        ip_origem=_ip_de_origem(request),
        solicitacao_provider=solicitacao_provider,
        recebimento_provider=recebimento_provider,
        db=db,
    )


@router.post("/nao-conformidades", response_model=dict, status_code=status.HTTP_201_CREATED)
async def registrar_nao_conformidade_sem_solicitacao(
    entrada: NaoConformidadeSemSolicitacaoEntrada,
    request: Request,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Registra a ocorrência de material sem solicitação ou sem etiqueta do AGHU."""
    return await recebimento_controller.registrar_nao_conformidade_sem_solicitacao(
        identificacao_material=entrada.identificacao_material,
        tipo_exame=entrada.tipo_exame,
        motivo_id=entrada.motivo_id,
        detalhamento=entrada.detalhamento,
        numero_cmce=entrada.numero_cmce,
        medico_solicitante=entrada.medico_solicitante,
        usuario=_usuario_do_token(token),
        ip_origem=_ip_de_origem(request),
        recebimento_provider=recebimento_provider,
        db=db,
    )


@router.get("/nao-conformidades/{nao_conformidade_id}", response_model=dict)
async def obter_termo_nao_conformidade(
    nao_conformidade_id: int = Path(ge=1),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> Dict[str, Any]:
    """Retorna os dados do termo de não conformidade."""
    return await recebimento_controller.obter_termo_nao_conformidade(
        nao_conformidade_id, solicitacao_provider, recebimento_provider
    )


@router.post(
    "/nao-conformidades/{nao_conformidade_id}/impressoes",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
async def registrar_impressao_do_termo(
    nao_conformidade_id: int = Path(ge=1),
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> Dict[str, Any]:
    """Registra a impressão do termo de não conformidade."""
    return await recebimento_controller.registrar_impressao_do_termo(
        nao_conformidade_id, _usuario_do_token(token), recebimento_provider
    )


@router.get("/exames/{exame_id}", response_model=dict)
async def obter_exame_para_impressao(
    exame_id: int = Path(ge=1),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> Dict[str, Any]:
    """Retorna o exame recebido com os dados da etiqueta e da ficha de trabalho."""
    return await recebimento_controller.obter_exame_para_impressao(
        exame_id, solicitacao_provider, recebimento_provider
    )


@router.post("/exames/{exame_id}/impressoes", response_model=dict, status_code=status.HTTP_201_CREATED)
async def registrar_impressao_do_exame(
    entrada: ImpressaoEntrada,
    exame_id: int = Path(ge=1),
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    recebimento_provider: RecebimentoProviderInterface = Depends(get_recebimento_provider),
) -> Dict[str, Any]:
    """Registra a impressão das etiquetas ou da ficha de trabalho (a ficha, uma única vez)."""
    return await recebimento_controller.registrar_impressao_do_exame(
        exame_id, entrada.tipo, entrada.numero_amostra, _usuario_do_token(token), recebimento_provider
    )
