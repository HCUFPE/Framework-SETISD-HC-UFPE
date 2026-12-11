"""
Regras da Administração: usuários e perfis (RF002) e escala de plantão da congelação.
=====================================================================================
O login é validado no AD (ou no Mock em desenvolvimento) antes do cadastro: nome, e-mail e
lotação vêm do AD, nunca do formulário. Toda alteração vai para `audit_logs` com o estado
anterior e o novo. Usuário não é excluído: é inativado (logins ficam gravados em exames e laudos).
"""
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from ..auth.auth import auth_handler
from ..helpers.audit_helper import registrar_auditoria
from ..models.usuario import PERFIL_RESIDENTE, ROTULOS_PERFIL
from ..providers.interfaces.administracao_provider_interface import AdministracaoProviderInterface

FUSO_HOSPITAL = ZoneInfo("America/Recife")
DIAS_DA_SEMANA = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
MAXIMO_DIAS_ESCALA = 62
LIMITE_BUSCA_AD = 20


def _hoje() -> date:
    """Dia atual no hospital. Isolada para os testes controlarem o relógio."""
    return datetime.now(FUSO_HOSPITAL).date()


def _erro(codigo: int, mensagem: str) -> HTTPException:
    """Erro no formato padrão `{"detail": "..."}`."""
    return HTTPException(status_code=codigo, detail=mensagem)


def _iso(momento: Optional[datetime]) -> Optional[str]:
    """ISO 8601 UTC; o SQLite devolve sem fuso, sempre em UTC."""
    if momento is None:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalizar_login(login: str) -> str:
    """Login do AD em minúsculas, sem domínio e sem espaços nas bordas."""
    limpo = (login or "").strip().lower()
    if "\\" in limpo:
        limpo = limpo.split("\\")[-1]
    return limpo


def _usuario_para_resposta(usuario: Dict[str, Any]) -> Dict[str, Any]:
    """Usuário para a tela."""
    return {
        **usuario,
        "perfil_rotulo": ROTULOS_PERFIL.get(usuario["perfil"] or "", "Sem perfil"),
        "ultimo_acesso_em": _iso(usuario["ultimo_acesso_em"]),
    }


def _exigir_perfil_valido(perfil: str) -> None:
    """Recusa perfis fora da lista do RF002."""
    if perfil not in ROTULOS_PERFIL:
        raise _erro(status.HTTP_400_BAD_REQUEST, "Perfil inválido.")


async def _exigir_usuario(login: str, provider: AdministracaoProviderInterface) -> Dict[str, Any]:
    """Usuário cadastrado ou 404."""
    usuario = await provider.obter_usuario(login)
    if usuario is None:
        raise _erro(status.HTTP_404_NOT_FOUND, f"Usuário '{login}' não está cadastrado no PATLOG.")
    return usuario


def listar_perfis() -> List[Dict[str, str]]:
    """Perfis que podem ser atribuídos, na ordem da tela."""
    return [{"codigo": codigo, "rotulo": rotulo} for codigo, rotulo in ROTULOS_PERFIL.items()]


async def listar_usuarios(provider: AdministracaoProviderInterface) -> List[Dict[str, Any]]:
    """Usuários cadastrados com o perfil ativo."""
    return [_usuario_para_resposta(usuario) for usuario in await provider.listar_usuarios()]


async def buscar_no_ad(nome: str, provider: AdministracaoProviderInterface) -> List[Dict[str, Any]]:
    """Busca no AD pelo nome (ou login) e marca quem já está cadastrado no PATLOG."""
    termo = (nome or "").strip()
    if len(termo) < 3:
        raise _erro(status.HTTP_400_BAD_REQUEST, "Informe ao menos 3 letras para buscar no AD.")
    achados = await run_in_threadpool(auth_handler.search_ad_users_by_name, termo, LIMITE_BUSCA_AD)
    # Login digitado direto (ex.: joao.silva) também vale, como no "Consultar AD" do framework.
    if " " not in termo and not any(item["username"] == _normalizar_login(termo) for item in achados):
        exato = await run_in_threadpool(auth_handler.search_ad_user, _normalizar_login(termo))
        if exato.get("exists"):
            achados.insert(0, exato)
    cadastrados = {usuario["login"] for usuario in await provider.listar_usuarios()}
    return [
        {
            "login": item["username"],
            "nome": item["displayName"],
            "email": item.get("email") or None,
            "lotacao": item.get("department") or None,
            "ja_cadastrado": item["username"] in cadastrados,
        }
        for item in achados
    ]


async def adicionar_usuario(
    login: str,
    perfil: str,
    usuario_logado: str,
    ip_origem: Optional[str],
    provider: AdministracaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Cadastra o usuário com os dados do AD e o perfil escolhido."""
    login = _normalizar_login(login)
    _exigir_perfil_valido(perfil)
    if not login:
        raise _erro(status.HTTP_400_BAD_REQUEST, "Informe o login do AD.")
    if await provider.obter_usuario(login) is not None:
        raise _erro(status.HTTP_409_CONFLICT, f"O usuário '{login}' já está cadastrado.")
    ad = await run_in_threadpool(auth_handler.search_ad_user, login)
    if not ad.get("exists"):
        raise _erro(status.HTTP_404_NOT_FOUND, f"Usuário '{login}' não foi localizado no Active Directory.")
    dados = {
        "login": login,
        "nome": ad.get("displayName") or login,
        "email": ad.get("email") or None,
        "lotacao": ad.get("department") or None,
    }
    try:
        criado = await provider.criar_usuario(dados, perfil, usuario_logado)
    except IntegrityError:
        raise _erro(status.HTTP_409_CONFLICT, f"O usuário '{login}' já está cadastrado.")
    await registrar_auditoria(
        db=db,
        usuario=usuario_logado,
        categoria="SEGURANCA",
        acao="CRIAR_USUARIO",
        recurso=f"usuario:{login}",
        dados_anteriores=None,
        dados_novos={**dados, "perfil": perfil, "ativo": True},
        ip_origem=ip_origem,
    )
    return _usuario_para_resposta(criado)


async def alterar_perfil(
    login: str,
    perfil: str,
    usuario_logado: str,
    ip_origem: Optional[str],
    provider: AdministracaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Troca o perfil do usuário."""
    _exigir_perfil_valido(perfil)
    antes = await _exigir_usuario(login, provider)
    if antes["perfil"] == perfil:
        return _usuario_para_resposta(antes)
    depois = await provider.alterar_perfil(login, perfil, usuario_logado)
    await registrar_auditoria(
        db=db,
        usuario=usuario_logado,
        categoria="SEGURANCA",
        acao="ALTERAR_PERFIL_USUARIO",
        recurso=f"usuario:{login}",
        dados_anteriores={"perfil": antes["perfil"]},
        dados_novos={"perfil": perfil},
        ip_origem=ip_origem,
    )
    return _usuario_para_resposta(depois)


async def alterar_situacao(
    login: str,
    ativo: bool,
    usuario_logado: str,
    ip_origem: Optional[str],
    provider: AdministracaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Ativa ou inativa o usuário (sem excluir)."""
    antes = await _exigir_usuario(login, provider)
    if not ativo and login == _normalizar_login(usuario_logado):
        raise _erro(status.HTTP_400_BAD_REQUEST, "Você não pode inativar o seu próprio usuário.")
    if antes["ativo"] == ativo:
        return _usuario_para_resposta(antes)
    depois = await provider.alterar_situacao(login, ativo)
    await registrar_auditoria(
        db=db,
        usuario=usuario_logado,
        categoria="SEGURANCA",
        acao="ATIVAR_USUARIO" if ativo else "INATIVAR_USUARIO",
        recurso=f"usuario:{login}",
        dados_anteriores={"ativo": antes["ativo"]},
        dados_novos={"ativo": ativo},
        ip_origem=ip_origem,
    )
    return _usuario_para_resposta(depois)


def _segunda_da_semana(dia: date) -> date:
    """Segunda-feira da semana do dia."""
    return dia - timedelta(days=dia.weekday())


async def listar_escala(
    inicio: Optional[date], dias: int, provider: AdministracaoProviderInterface
) -> Dict[str, Any]:
    """Escala dia a dia a partir de `inicio` (padrão: segunda-feira desta semana)."""
    if dias < 1 or dias > MAXIMO_DIAS_ESCALA:
        raise _erro(status.HTTP_400_BAD_REQUEST, f"Informe de 1 a {MAXIMO_DIAS_ESCALA} dias.")
    inicio = inicio or _segunda_da_semana(_hoje())
    fim = inicio + timedelta(days=dias - 1)
    por_dia = {item["dia"]: item for item in await provider.listar_escala(inicio, fim)}
    hoje = _hoje()
    resposta = []
    for deslocamento in range(dias):
        dia = inicio + timedelta(days=deslocamento)
        item = por_dia.get(dia)
        resposta.append(
            {
                "dia": dia.isoformat(),
                "rotulo": f"{DIAS_DA_SEMANA[dia.weekday()]} {dia.strftime('%d/%m')}",
                "hoje": dia == hoje,
                "residente_login": item["residente_login"] if item else None,
                "residente_nome": item["residente_nome"] if item else None,
            }
        )
    return {"inicio": inicio.isoformat(), "fim": fim.isoformat(), "dias": resposta}


async def salvar_escala(
    dias: List[Dict[str, Any]],
    usuario_logado: str,
    ip_origem: Optional[str],
    provider: AdministracaoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Grava a escala informada. Só residentes ativos podem ser escalados."""
    if not dias:
        raise _erro(status.HTTP_400_BAD_REQUEST, "Informe ao menos um dia da escala.")
    if len({item["dia"] for item in dias}) != len(dias):
        raise _erro(status.HTTP_400_BAD_REQUEST, "Há dias repetidos na escala.")
    if max(item["dia"] for item in dias) - min(item["dia"] for item in dias) > timedelta(days=MAXIMO_DIAS_ESCALA):
        raise _erro(status.HTTP_400_BAD_REQUEST, f"A escala pode ter no máximo {MAXIMO_DIAS_ESCALA} dias por vez.")

    residentes = {
        usuario["login"]
        for usuario in await provider.listar_usuarios()
        if usuario["ativo"] and usuario["perfil"] == PERFIL_RESIDENTE
    }
    normalizados = []
    for item in dias:
        login = _normalizar_login(item.get("residente_login") or "") or None
        if login is not None and login not in residentes:
            raise _erro(
                status.HTTP_400_BAD_REQUEST,
                f"'{login}' não é um residente ativo no PATLOG.",
            )
        normalizados.append({"dia": item["dia"], "residente_login": login})

    mudancas = await provider.salvar_escala(normalizados, usuario_logado)
    if mudancas:
        await registrar_auditoria(
            db=db,
            usuario=usuario_logado,
            categoria="CONFIGURACAO",
            acao="ALTERAR_ESCALA_PLANTAO_CONGELACAO",
            recurso="escala_plantao_congelacao",
            dados_anteriores={m["dia"].isoformat(): m["antes"] for m in mudancas},
            dados_novos={m["dia"].isoformat(): m["depois"] for m in mudancas},
            ip_origem=ip_origem,
        )
    inicio = min(item["dia"] for item in dias)
    fim = max(item["dia"] for item in dias)
    return {
        "alterados": len(mudancas),
        **(await listar_escala(inicio, (fim - inicio).days + 1, provider)),
    }


async def autorizar_login(user: Dict[str, Any], provider: AdministracaoProviderInterface) -> Dict[str, Any]:
    """
    Etapa 2 da segurança (AGENTS.md, seção 8): depois da senha validada no AD, aplica o cadastro
    local. Usuário inativo no PATLOG não entra; o ativo leva o perfil local no token.

    Quem ainda não foi cadastrado continua entrando pelos grupos do AD (transição do MVP, para não
    bloquear a equipe enquanto a Administração cadastra todo mundo).
    """
    login = _normalizar_login(user.get("username", ""))
    local = await provider.obter_usuario(login) if login else None
    if local is None:
        return user
    if not local["ativo"]:
        raise _erro(status.HTTP_403_FORBIDDEN, "Seu acesso ao PATLOG está inativo. Procure a administração do setor.")
    await provider.registrar_acesso(login, datetime.now(timezone.utc))
    return {**user, "perfil_local": local["perfil"]}
