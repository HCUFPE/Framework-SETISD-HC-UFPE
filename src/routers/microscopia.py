"""Rotas da Microscopia, Laudos, Complementos e Laudo de IHQ (RF012-RF029, UC018)."""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, Path, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..controllers import microscopia_controller
from ..dependencies import get_microscopia_provider, get_solicitacao_provider
from ..providers.interfaces.microscopia_provider_interface import MicroscopiaProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from ..resources.database import get_app_db_session
from .recebimento import STRATEGY, _ip_de_origem, _usuario_do_token

router = APIRouter(
    prefix="/api/microscopia",
    tags=["Microscopia e Laudos"],
    dependencies=[Depends(auth_handler.decode_token)],
)


class LaudoEntrada(BaseModel):
    tipo: Optional[str] = Field(default=None, pattern="^(DEFINITIVO|PROVISORIO|ADENDO)$")
    situacao: Optional[str] = Field(
        default=None, pattern="^(EM_ELABORACAO|PRE_LAUDO|EM_DISCUSSAO)$"
    )
    desfecho: Optional[str] = Field(default=None, pattern="^(DIAGNOSTICO|AMOSTRA_INSUFICIENTE)$")
    microscopia_texto: Optional[str] = Field(default=None, max_length=50000)
    texto: Optional[str] = Field(default=None, max_length=50000)
    comentario_residente: Optional[str] = Field(default=None, max_length=2000)
    liberar_com_hp: Optional[StrictBool] = None
    residente: Optional[str] = Field(default=None, max_length=100)
    patologista: Optional[str] = Field(default=None, max_length=100)


class LaudoRegistradoEntrada(BaseModel):
    registrado: StrictBool


class ReservaEdicaoEntrada(BaseModel):
    assumir: StrictBool


class CorrecaoMacroEntrada(BaseModel):
    descricao_macroscopica: str = Field(min_length=1, max_length=20000)
    justificativa: str = Field(min_length=3, max_length=1000)


class RetornoSetorEntrada(BaseModel):
    tipo_retorno: str = Field(pattern="^(RETORNO_CORRECAO|RETORNO_ERRO)$")
    motivo: str = Field(min_length=3, max_length=1000)


class ComplementoEntrada(BaseModel):
    tipo: str = Field(
        pattern="^(NOVO_RECORTE|COLORACAO_ESPECIAL|REVISAO_PECA|IHQ|REDE_TERCEIRIZADA)$"
    )
    cassete_id: Optional[StrictInt] = Field(default=None, ge=1)
    coloracao_id: Optional[StrictInt] = Field(default=None, ge=1)
    instituicao_externa: Optional[str] = Field(default=None, max_length=150)
    descricao: Optional[str] = Field(default=None, max_length=2000)


class ConclusaoComplementoEntrada(BaseModel):
    qtde_laminas_novas: Optional[StrictInt] = Field(default=None, ge=0, le=999)


class ResultadoAnticorpoEntrada(BaseModel):
    id: StrictInt = Field(ge=1)
    resultado: Optional[str] = Field(default=None, max_length=500)
    percentual_celulas: Optional[str] = Field(default=None, max_length=50)
    intensidade: Optional[str] = Field(default=None, max_length=50)
    padrao: Optional[str] = Field(default=None, max_length=150)


class AdicionarAnticorpoEntrada(BaseModel):
    anticorpo_id: StrictInt = Field(ge=1)


class LaudoIhqEntrada(LaudoEntrada):
    resultados_anticorpos: List[ResultadoAnticorpoEntrada] = Field(default_factory=list)


@router.get("/coloracoes", response_model=List[dict])
async def listar_coloracoes(
    somente_especiais: bool = Query(default=False),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
) -> List[Dict[str, Any]]:
    return await microscopia_controller.listar_coloracoes(somente_especiais, provider)


@router.get("/profissionais", response_model=List[dict])
async def listar_profissionais(
    perfis: Optional[str] = Query(default=None, description="Perfis separados por vírgula"),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
) -> List[Dict[str, Any]]:
    lista = [p.strip() for p in perfis.split(",") if p.strip()] if perfis else None
    return await microscopia_controller.listar_profissionais(lista, provider)


@router.get("/fila", response_model=dict)
async def listar_fila(
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.listar_fila(provider, db)


@router.post("/fila/confirmar-chegada/{exame_id}", response_model=dict)
async def confirmar_chegada(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.confirmar_chegada(
        exame_id, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.get("/exames/{exame_id}", response_model=dict)
async def obter_detalhe(
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Dict[str, Any]:
    return await microscopia_controller.obter_detalhe(
        exame_id, _usuario_do_token(payload), provider, solicitacao_provider
    )


@router.put("/exames/{exame_id}/edicao", response_model=dict)
async def alterar_reserva_edicao(
    entrada: ReservaEdicaoEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.alterar_reserva_edicao(
        exame_id, entrada.assumir, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.put("/exames/{exame_id}/laudo", response_model=dict)
async def salvar_laudo(
    entrada: LaudoEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.salvar_laudo(
        exame_id,
        entrada.model_dump(exclude_unset=True),
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        db,
    )


@router.post("/exames/{exame_id}/laudo/aprovar", response_model=dict)
async def aprovar_laudo(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.aprovar_laudo(
        exame_id, payload, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.put("/exames/{exame_id}/laudo/registrado-aghu", response_model=dict)
async def marcar_laudo_aghu(
    entrada: LaudoRegistradoEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.marcar_laudo_aghu(
        exame_id, entrada.registrado, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.post("/exames/{exame_id}/concluir", response_model=dict)
async def concluir_exame(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.concluir_exame(
        exame_id, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.post("/exames/{exame_id}/corrigir-macroscopia", response_model=dict)
async def corrigir_macroscopia(
    entrada: CorrecaoMacroEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.corrigir_macroscopia(
        exame_id,
        entrada.descricao_macroscopica,
        entrada.justificativa,
        payload,
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        db,
    )


@router.post("/exames/{exame_id}/retornar", response_model=dict)
async def retornar_setor(
    entrada: RetornoSetorEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.retornar_setor(
        exame_id,
        entrada.tipo_retorno,
        entrada.motivo,
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        db,
    )


@router.post("/exames/{exame_id}/complementos", response_model=dict, status_code=201)
async def solicitar_complemento(
    entrada: ComplementoEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.solicitar_complemento(
        exame_id,
        entrada.model_dump(),
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        db,
    )


@router.post("/complementos/{pedido_id}/concluir", response_model=dict)
async def concluir_complemento(
    entrada: ConclusaoComplementoEntrada,
    request: Request,
    pedido_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.concluir_complemento(
        pedido_id,
        entrada.model_dump(),
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        db,
    )


@router.post("/complementos/{pedido_id}/cancelar", response_model=dict)
async def cancelar_complemento(
    request: Request,
    pedido_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.cancelar_complemento(
        pedido_id, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.post("/complementos/{pedido_id}/retorno-rede", response_model=dict)
async def registrar_retorno_rede(
    request: Request,
    pedido_id: int = Path(ge=1),
    data_laudo_externo: str = Form(...),
    material_devolvido: bool = Form(default=False),
    arquivo: Optional[UploadFile] = File(default=None),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.registrar_retorno_rede(
        pedido_id,
        data_laudo_externo,
        material_devolvido,
        arquivo,
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        db,
    )


@router.get("/complementos/{pedido_id}/pdf")
async def baixar_pdf_rede(
    pedido_id: int = Path(ge=1),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
) -> FileResponse:
    caminho, nome = await microscopia_controller.obter_arquivo_pdf_rede(pedido_id, provider)
    return FileResponse(path=caminho, media_type="application/pdf", filename=nome)


# --- Laudo de IHQ (Tela 22 / UC018) ---


@router.get("/ihq/{exame_id}", response_model=dict)
async def obter_detalhe_laudo_ihq(
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
) -> Dict[str, Any]:
    return await microscopia_controller.obter_detalhe_laudo_ihq(
        exame_id, _usuario_do_token(payload), provider, solicitacao_provider
    )


@router.put("/ihq/{exame_id}", response_model=dict)
async def salvar_laudo_ihq(
    entrada: LaudoIhqEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.salvar_laudo_ihq(
        exame_id,
        entrada.model_dump(exclude_unset=True),
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        solicitacao_provider,
        db,
    )


@router.post("/ihq/{exame_id}/aprovar", response_model=dict)
async def aprovar_laudo_ihq(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.aprovar_laudo_ihq(
        exame_id, payload, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.post("/ihq/{exame_id}/concluir", response_model=dict)
async def concluir_laudo_ihq(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.concluir_laudo_ihq(
        exame_id, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.post("/ihq/{exame_id}/nova-rodada", response_model=dict)
async def solicitar_nova_rodada_ihq(
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.solicitar_nova_rodada_ihq(
        exame_id, _usuario_do_token(payload), _ip_de_origem(request), provider, db
    )


@router.post("/ihq/{exame_id}/anticorpos", response_model=dict, status_code=201)
async def adicionar_anticorpo_ihq(
    entrada: AdicionarAnticorpoEntrada,
    request: Request,
    exame_id: int = Path(ge=1),
    payload: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: MicroscopiaProviderInterface = Depends(get_microscopia_provider),
    solicitacao_provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider(STRATEGY)),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await microscopia_controller.adicionar_anticorpo_ihq(
        exame_id,
        entrada.anticorpo_id,
        _usuario_do_token(payload),
        _ip_de_origem(request),
        provider,
        solicitacao_provider,
        db,
    )
