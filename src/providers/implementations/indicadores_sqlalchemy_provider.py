"""Leitura dos Indicadores e urgências (RF019, RF020, RF030) no banco local, com SQLAlchemy."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from ...models.exame import (
    ACAO_CANCELAMENTO,
    ETAPA_ARQUIVO,
    ETAPA_CANCELADO,
    ETAPA_ESTORNADO,
    Congelacao,
    Exame,
    NaoConformidade,
)
from ...models.macroscopia_processamento import FluxoExame
from ...models.usuario import EscalaPlantaoCongelacao, Usuario
from ..interfaces.indicadores_provider_interface import IndicadoresProviderInterface


class IndicadoresSqlalchemyProvider(IndicadoresProviderInterface):
    """Implementação sobre exames, fluxo, congelações, não conformidades e escala."""

    def __init__(self, session: AsyncSession) -> None:
        """Guarda a sessão do banco local."""
        self.session = session

    async def listar_exames_em_aberto(self) -> List[Dict[str, Any]]:
        """Exames ainda não liberados."""
        origem = aliased(Exame)
        cancelados = select(NaoConformidade.exame_id).where(
            NaoConformidade.acao == ACAO_CANCELAMENTO,
            NaoConformidade.exame_id.is_not(None),
            NaoConformidade.deleted_at.is_(None),
        )
        etapa = func.coalesce(FluxoExame.etapa_atual, Exame.etapa_atual)
        resultado = await self.session.execute(
            select(Exame, FluxoExame, Congelacao, origem.tipo)
            .outerjoin(FluxoExame, FluxoExame.exame_id == Exame.id)
            .outerjoin(Congelacao, Congelacao.exame_id == Exame.id)
            .outerjoin(origem, origem.id == Exame.exame_origem_id)
            .where(
                Exame.deleted_at.is_(None),
                etapa != ETAPA_ARQUIVO,
                Exame.etapa_atual.not_in([ETAPA_ESTORNADO, ETAPA_CANCELADO]),
                Congelacao.concluido_em.is_(None),
                Exame.id.not_in(cancelados),
            )
            .order_by(Exame.recebido_em, Exame.id)
        )
        return [
            {
                "exame_id": exame.id,
                "numero_interno": exame.numero_interno,
                "tipo": exame.tipo,
                "urgente": bool(exame.urgente),
                "etapa": fluxo.etapa_atual if fluxo is not None else exame.etapa_atual,
                "chegou_etapa_em": fluxo.chegou_setor_em if fluxo is not None else exame.recebido_em,
                "recebido_em": exame.recebido_em,
                "tipo_origem": tipo_origem,
                "co_tem_laudo": bool(congelacao is not None and (congelacao.laudo_texto or "").strip()),
                "co_laudo_copiado": bool(congelacao is not None and congelacao.laudo_copiado_aghu),
            }
            for exame, fluxo, congelacao, tipo_origem in resultado.all()
        ]

    async def listar_liberados(self, inicio: datetime, fim: datetime) -> List[Dict[str, Any]]:
        """CO concluídos e demais exames que chegaram ao Arquivo no período."""
        congelacoes = await self.session.execute(
            select(Exame.tipo, Exame.recebido_em, Congelacao.concluido_em)
            .join(Congelacao, Congelacao.exame_id == Exame.id)
            .where(
                Exame.deleted_at.is_(None),
                Congelacao.concluido_em >= inicio,
                Congelacao.concluido_em < fim,
            )
        )
        arquivados = await self.session.execute(
            select(Exame.tipo, Exame.recebido_em, FluxoExame.chegou_setor_em)
            .join(FluxoExame, FluxoExame.exame_id == Exame.id)
            .where(
                Exame.deleted_at.is_(None),
                FluxoExame.etapa_atual == ETAPA_ARQUIVO,
                FluxoExame.chegou_setor_em >= inicio,
                FluxoExame.chegou_setor_em < fim,
            )
        )
        return [
            {"tipo": tipo, "recebido_em": recebido_em, "liberado_em": liberado_em}
            for tipo, recebido_em, liberado_em in [*congelacoes.all(), *arquivados.all()]
        ]

    async def contar_nao_conformidades(self, inicio: datetime, fim: datetime) -> Dict[str, int]:
        """Total e contagem por ação."""
        resultado = await self.session.execute(
            select(NaoConformidade.acao, NaoConformidade.codigo_solicitacao.is_(None), func.count())
            .where(
                NaoConformidade.deleted_at.is_(None),
                and_(NaoConformidade.registrado_em >= inicio, NaoConformidade.registrado_em < fim),
            )
            .group_by(NaoConformidade.acao, NaoConformidade.codigo_solicitacao.is_(None))
        )
        contagem: Dict[str, int] = {"total": 0, "SEM_SOLICITACAO": 0}
        for acao, sem_solicitacao, quantidade in resultado.all():
            contagem["total"] += quantidade
            if sem_solicitacao:
                contagem["SEM_SOLICITACAO"] += quantidade
            else:
                contagem[acao] = contagem.get(acao, 0) + quantidade
        return contagem

    async def residente_de_plantao(self, dia: date) -> Optional[Dict[str, Any]]:
        """Residente escalado no dia."""
        linha = (
            await self.session.execute(
                select(EscalaPlantaoCongelacao.residente_login, Usuario.nome)
                .outerjoin(Usuario, Usuario.login == EscalaPlantaoCongelacao.residente_login)
                .where(or_(EscalaPlantaoCongelacao.dia == dia))
            )
        ).first()
        if linha is None:
            return None
        login, nome = linha
        return {"login": login, "nome": nome or login}
