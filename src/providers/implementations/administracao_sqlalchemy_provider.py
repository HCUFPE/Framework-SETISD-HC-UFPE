"""Persistência da Administração (usuários, perfis e escala) no banco local, com SQLAlchemy."""
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.usuario import EscalaPlantaoCongelacao, Usuario, UsuarioPerfil
from ..interfaces.administracao_provider_interface import AdministracaoProviderInterface


def _usuario_para_dict(usuario: Usuario, perfil: Optional[str]) -> Dict[str, Any]:
    """Converte o usuário em dicionário, com o perfil ativo."""
    return {
        "login": usuario.login,
        "nome": usuario.nome,
        "email": usuario.email,
        "lotacao": usuario.lotacao,
        "ativo": bool(usuario.ativo),
        "ultimo_acesso_em": usuario.ultimo_acesso_em,
        "perfil": perfil,
    }


class AdministracaoSqlalchemyProvider(AdministracaoProviderInterface):
    """Implementação sobre `usuarios`, `usuarios_perfis` e `escalas_plantao_congelacao`."""

    def __init__(self, session: AsyncSession) -> None:
        """Guarda a sessão do banco local."""
        self.session = session

    def _consulta_usuarios(self) -> Any:
        """Usuários com o perfil ativo (junção externa: pode não haver perfil)."""
        return select(Usuario, UsuarioPerfil.perfil).outerjoin(
            UsuarioPerfil, (UsuarioPerfil.login == Usuario.login) & (UsuarioPerfil.ativo.is_(True))
        )

    async def listar_usuarios(self) -> List[Dict[str, Any]]:
        """Usuários por nome."""
        resultado = await self.session.execute(self._consulta_usuarios().order_by(Usuario.nome, Usuario.login))
        return [_usuario_para_dict(usuario, perfil) for usuario, perfil in resultado.all()]

    async def obter_usuario(self, login: str) -> Optional[Dict[str, Any]]:
        """Usuário pelo login, ou None."""
        linha = (await self.session.execute(self._consulta_usuarios().where(Usuario.login == login))).first()
        return _usuario_para_dict(*linha) if linha else None

    async def _commit(self) -> None:
        """Confirma a transação ou desfaz tudo."""
        try:
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

    async def criar_usuario(self, dados: Dict[str, Any], perfil: str, registrado_por: str) -> Dict[str, Any]:
        """Grava o usuário e o perfil."""
        self.session.add(
            Usuario(
                login=dados["login"],
                nome=dados["nome"],
                email=dados.get("email"),
                lotacao=dados.get("lotacao"),
                ativo=True,
            )
        )
        await self.session.flush()
        self.session.add(UsuarioPerfil(login=dados["login"], perfil=perfil, ativo=True, registrado_por=registrado_por))
        await self._commit()
        return await self.obter_usuario(dados["login"])  # type: ignore[return-value]

    async def alterar_perfil(self, login: str, perfil: str, registrado_por: str) -> Dict[str, Any]:
        """Troca o perfil ativo, mantendo o anterior como histórico."""
        atuais = (
            await self.session.execute(
                select(UsuarioPerfil).where(UsuarioPerfil.login == login, UsuarioPerfil.ativo.is_(True))
            )
        ).scalars().all()
        for registro in atuais:
            registro.ativo = False
        await self.session.flush()
        self.session.add(UsuarioPerfil(login=login, perfil=perfil, ativo=True, registrado_por=registrado_por))
        await self._commit()
        return await self.obter_usuario(login)  # type: ignore[return-value]

    async def alterar_situacao(self, login: str, ativo: bool) -> Dict[str, Any]:
        """Ativa ou inativa o usuário."""
        usuario = await self.session.get(Usuario, login)
        if usuario is None:
            raise LookupError(login)
        usuario.ativo = ativo
        await self._commit()
        return await self.obter_usuario(login)  # type: ignore[return-value]

    async def registrar_acesso(self, login: str, momento: datetime) -> None:
        """Grava o último acesso."""
        usuario = await self.session.get(Usuario, login)
        if usuario is not None:
            usuario.ultimo_acesso_em = momento.astimezone(timezone.utc).replace(tzinfo=None)
            await self._commit()

    async def listar_escala(self, inicio: date, fim: date) -> List[Dict[str, Any]]:
        """Dias da escala no intervalo, com o nome do residente."""
        resultado = await self.session.execute(
            select(EscalaPlantaoCongelacao, Usuario.nome)
            .outerjoin(Usuario, Usuario.login == EscalaPlantaoCongelacao.residente_login)
            .where(EscalaPlantaoCongelacao.dia >= inicio, EscalaPlantaoCongelacao.dia <= fim)
            .order_by(EscalaPlantaoCongelacao.dia)
        )
        return [
            {
                "dia": escala.dia,
                "residente_login": escala.residente_login,
                "residente_nome": nome or escala.residente_login,
                "registrado_por": escala.registrado_por,
            }
            for escala, nome in resultado.all()
        ]

    async def salvar_escala(self, dias: List[Dict[str, Any]], registrado_por: str) -> List[Dict[str, Any]]:
        """Grava os dias informados e devolve o que mudou."""
        mudancas: List[Dict[str, Any]] = []
        for item in dias:
            atual = await self.session.get(EscalaPlantaoCongelacao, item["dia"])
            antes = atual.residente_login if atual else None
            depois = item["residente_login"]
            if antes == depois:
                continue
            if depois is None:
                await self.session.delete(atual)
            elif atual is None:
                self.session.add(
                    EscalaPlantaoCongelacao(dia=item["dia"], residente_login=depois, registrado_por=registrado_por)
                )
            else:
                atual.residente_login = depois
                atual.registrado_por = registrado_por
                atual.registrado_em = datetime.now(timezone.utc)
            mudancas.append({"dia": item["dia"], "antes": antes, "depois": depois})
        await self._commit()
        return mudancas
