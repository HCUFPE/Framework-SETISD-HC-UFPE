from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Request, status
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..controllers import macroscopia_processamento_controller as controller
from ..resources.database import get_app_db_session

router = APIRouter(
    prefix="/api/fluxo",
    tags=["Macroscopia e Processamento"],
    dependencies=[Depends(auth_handler.decode_token)],
)

SetorPath = Annotated[
    str,
    Path(pattern="^(macroscopia|processamento|ihq|microscopia|citopatologia|arquivo)$"),
]
CasoIdPath = Annotated[str, Path(min_length=1, max_length=30, pattern=r"^\d+$")]


class CasseteEntrada(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    amostra_numero: StrictInt = Field(ge=1)
    amostra_topografia: str = Field(min_length=1, max_length=120)
    fragmentos: str = Field(min_length=1, max_length=30)
    processamento: str = Field(default="Histotécnico", max_length=40)
    coloracao: str = Field(default="HE", max_length=40)


class MacroscopiaEntrada(BaseModel):
    mascara_utilizada: Optional[str] = Field(default=None, max_length=80)
    descricao_final: str = Field(min_length=1, max_length=10000)
    cassetes: List[CasseteEntrada] = Field(default_factory=list)


class EtapaCasseteEntrada(BaseModel):
    etapa: str = Field(pattern="^(histotecnico|inclusao|corte|coloracao_he|montagem)$")
    concluida: StrictBool = True


class LaminaExtraEntrada(BaseModel):
    cassete_codigo: str = Field(min_length=1, max_length=10)
    coloracao: str = Field(min_length=1, max_length=60)
    quantidade: StrictInt = Field(default=1, ge=1, le=20)
    pedido_por: str = Field(min_length=1, max_length=120)


def _usuario_do_token(payload: Dict[str, Any]) -> str:
    usuario = payload.get("sub")
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sem identificação do usuário.",
        )
    return usuario


def _ip_de_origem(request: Request) -> Optional[str]:
    return request.client.host if request.client else None


@router.get("/filas/{setor}", response_model=dict)
async def listar_fila_setor(
    setor: SetorPath,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await controller.listar_fila_setor(setor, _usuario_do_token(token), db)


@router.post("/filas/{setor}/confirmar-chegada/{caso_id}", response_model=dict)
async def confirmar_chegada_setor(
    setor: SetorPath,
    caso_id: CasoIdPath,
    request: Request,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await controller.confirmar_chegada_setor(
        setor, caso_id, _usuario_do_token(token), _ip_de_origem(request), db
    )


@router.get("/macroscopia/{caso_id}", response_model=dict)
async def obter_detalhe_macroscopia(
    caso_id: CasoIdPath,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await controller.obter_detalhe_macroscopia(caso_id, _usuario_do_token(token), db)


@router.put("/macroscopia/{caso_id}/rascunho", response_model=dict)
async def salvar_rascunho_macroscopia(
    caso_id: CasoIdPath,
    entrada: MacroscopiaEntrada,
    request: Request,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await controller.salvar_macroscopia(
        caso_id,
        entrada.mascara_utilizada,
        entrada.descricao_final,
        [c.model_dump() for c in entrada.cassetes],
        False,
        _usuario_do_token(token),
        _ip_de_origem(request),
        db,
    )


@router.post("/macroscopia/{caso_id}/concluir", response_model=dict)
async def concluir_macroscopia(
    caso_id: CasoIdPath,
    entrada: MacroscopiaEntrada,
    request: Request,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    if not entrada.cassetes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Adicione ao menos um cassete antes de concluir a Macroscopia.",
        )
    return await controller.salvar_macroscopia(
        caso_id,
        entrada.mascara_utilizada,
        entrada.descricao_final,
        [c.model_dump() for c in entrada.cassetes],
        True,
        _usuario_do_token(token),
        _ip_de_origem(request),
        db,
    )


@router.get("/processamento/{caso_id}", response_model=dict)
async def obter_detalhe_processamento(
    caso_id: CasoIdPath,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await controller.obter_detalhe_processamento(caso_id, _usuario_do_token(token), db)


@router.patch("/processamento/{caso_id}/cassetes/{cassete_codigo}/etapas", response_model=dict)
async def registrar_etapa_cassete(
    caso_id: CasoIdPath,
    cassete_codigo: str,
    entrada: EtapaCasseteEntrada,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await controller.registrar_etapa_cassete(
        caso_id, cassete_codigo, entrada.etapa, _usuario_do_token(token), db
    )


@router.post("/processamento/{caso_id}/laminas", response_model=dict)
async def cadastrar_lamina_extra(
    caso_id: CasoIdPath,
    entrada: LaminaExtraEntrada,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await controller.cadastrar_lamina_extra(
        caso_id,
        entrada.cassete_codigo,
        entrada.coloracao,
        entrada.quantidade,
        entrada.pedido_por,
        _usuario_do_token(token),
        db,
    )


@router.post("/processamento/{caso_id}/encaminhar-microscopia", response_model=dict)
async def encaminhar_para_microscopia(
    caso_id: CasoIdPath,
    request: Request,
    token: Dict[str, Any] = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    return await controller.encaminhar_para_microscopia(
        caso_id, _usuario_do_token(token), _ip_de_origem(request), db
    )