"""Rotas da Administração: usuários e perfis (RF002) e escala de plantão da congelação."""
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import Perfil, auth_handler, require_profile
from ..controllers import administracao_controller
from ..dependencies import get_administracao_provider
from ..providers.interfaces.administracao_provider_interface import AdministracaoProviderInterface
from ..resources.database import get_app_db_session
from .recebimento import _ip_de_origem, _usuario_do_token

router = APIRouter(
    prefix="/api/administracao",
    tags=["Administração"],
    dependencies=[Depends(auth_handler.decode_token)],
)

# Gestão de usuários e da escala: administrador (grupo do AD ou perfil local ADMIN_SETOR).
somente_administrador = require_profile(Perfil.ADMIN, Perfil.TECNICO_ADMINISTRATIVO)

Login = Path(min_length=2, max_length=80, pattern=r"^[\w.\-]+$")


class NovoUsuario(BaseModel):
    """Login do AD e perfil inicial."""

    login: str = Field(min_length=2, max_length=80, pattern=r"^[\w.\-\\]+$")
    perfil: str = Field(min_length=1, max_length=30)


class PerfilEntrada(BaseModel):
    """Novo perfil do usuário."""

    perfil: str = Field(min_length=1, max_length=30)


class SituacaoEntrada(BaseModel):
    """Ativo ou inativo."""

    ativo: StrictBool


class DiaDaEscala(BaseModel):
    """Residente de um dia; vazio tira o dia da escala."""

    dia: date
    residente_login: Optional[str] = Field(default=None, max_length=80)


class EscalaEntrada(BaseModel):
    """Dias alterados na escala."""

    dias: List[DiaDaEscala] = Field(min_length=1, max_length=62)


@router.get("/perfis", response_model=List[dict])
async def listar_perfis() -> List[Dict[str, str]]:
    """Perfis que podem ser atribuídos."""
    return administracao_controller.listar_perfis()


@router.get("/usuarios", response_model=List[dict], dependencies=[Depends(somente_administrador)])
async def listar_usuarios(
    provider: AdministracaoProviderInterface = Depends(get_administracao_provider),
) -> List[Dict[str, Any]]:
    """Usuários cadastrados no PATLOG."""
    return await administracao_controller.listar_usuarios(provider)


@router.get("/ad/usuarios", response_model=List[dict], dependencies=[Depends(somente_administrador)])
async def buscar_no_ad(
    nome: str = Query(min_length=1, max_length=80),
    provider: AdministracaoProviderInterface = Depends(get_administracao_provider),
) -> List[Dict[str, Any]]:
    """Busca no AD pelo nome (ou login)."""
    return await administracao_controller.buscar_no_ad(nome, provider)


@router.post("/usuarios", response_model=dict, status_code=201)
async def adicionar_usuario(
    entrada: NovoUsuario,
    request: Request,
    token: Dict[str, Any] = Depends(somente_administrador),
    provider: AdministracaoProviderInterface = Depends(get_administracao_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Cadastra um usuário validado no AD."""
    return await administracao_controller.adicionar_usuario(
        entrada.login, entrada.perfil, _usuario_do_token(token), _ip_de_origem(request), provider, db
    )


@router.put("/usuarios/{login}/perfil", response_model=dict)
async def alterar_perfil(
    entrada: PerfilEntrada,
    request: Request,
    login: str = Login,
    token: Dict[str, Any] = Depends(somente_administrador),
    provider: AdministracaoProviderInterface = Depends(get_administracao_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Troca o perfil do usuário."""
    return await administracao_controller.alterar_perfil(
        login, entrada.perfil, _usuario_do_token(token), _ip_de_origem(request), provider, db
    )


@router.put("/usuarios/{login}/situacao", response_model=dict)
async def alterar_situacao(
    entrada: SituacaoEntrada,
    request: Request,
    login: str = Login,
    token: Dict[str, Any] = Depends(somente_administrador),
    provider: AdministracaoProviderInterface = Depends(get_administracao_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Ativa ou inativa o usuário."""
    return await administracao_controller.alterar_situacao(
        login, entrada.ativo, _usuario_do_token(token), _ip_de_origem(request), provider, db
    )


@router.get("/escala-plantao", response_model=dict)
async def listar_escala(
    inicio: Optional[date] = Query(default=None),
    dias: int = Query(default=7, ge=1, le=62),
    provider: AdministracaoProviderInterface = Depends(get_administracao_provider),
) -> Dict[str, Any]:
    """Escala de plantão da congelação (leitura para todos os perfis)."""
    return await administracao_controller.listar_escala(inicio, dias, provider)


@router.put("/escala-plantao", response_model=dict)
async def salvar_escala(
    entrada: EscalaEntrada,
    request: Request,
    token: Dict[str, Any] = Depends(somente_administrador),
    provider: AdministracaoProviderInterface = Depends(get_administracao_provider),
    db: AsyncSession = Depends(get_app_db_session),
) -> Dict[str, Any]:
    """Grava a escala."""
    return await administracao_controller.salvar_escala(
        [item.model_dump() for item in entrada.dias], _usuario_do_token(token), _ip_de_origem(request), provider, db
    )
