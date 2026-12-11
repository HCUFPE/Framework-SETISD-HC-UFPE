"""Leitura das não conformidades (RF011, RF019, UC013) no banco local, com SQLAlchemy."""
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.exame import Exame, MotivoNaoConformidade, NaoConformidade
from ..interfaces.nao_conformidade_provider_interface import NaoConformidadeProviderInterface


class NaoConformidadeSqlalchemyProvider(NaoConformidadeProviderInterface):
    """Implementação sobre `nao_conformidades`, com o motivo e o exame (quando existe)."""

    def __init__(self, session: AsyncSession) -> None:
        """Guarda a sessão do banco local."""
        self.session = session

    async def listar_por_periodo(
        self,
        inicio: datetime,
        fim: datetime,
        motivo_id: Optional[int] = None,
        situacoes: Optional[Sequence[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Não conformidades do período, da mais recente à mais antiga."""
        consulta = (
            select(NaoConformidade, MotivoNaoConformidade.descricao, Exame)
            .join(MotivoNaoConformidade, MotivoNaoConformidade.id == NaoConformidade.motivo_id)
            .outerjoin(Exame, Exame.id == NaoConformidade.exame_id)
            .where(
                NaoConformidade.deleted_at.is_(None),
                NaoConformidade.registrado_em >= inicio,
                NaoConformidade.registrado_em < fim,
            )
            .order_by(NaoConformidade.registrado_em.desc(), NaoConformidade.id.desc())
        )
        if motivo_id is not None:
            consulta = consulta.where(NaoConformidade.motivo_id == motivo_id)
        if situacoes is not None:
            consulta = consulta.where(NaoConformidade.situacao.in_(list(situacoes)))

        resultado = await self.session.execute(consulta)
        return [
            {
                "id": registro.id,
                "codigo_solicitacao": registro.codigo_solicitacao,
                "identificacao_material": registro.identificacao_material,
                "tipo_exame": registro.tipo_exame,
                "exame_id": registro.exame_id,
                "numero_interno": exame.numero_interno if exame is not None else None,
                "prontuario": exame.prontuario if exame is not None else None,
                "origem": exame.origem if exame is not None else None,
                "unidade": exame.unidade if exame is not None else None,
                "momento": registro.momento,
                "acao": registro.acao,
                "motivo_id": registro.motivo_id,
                "motivo": motivo,
                "detalhamento": registro.detalhamento,
                "situacao": registro.situacao,
                "resolvida_por": registro.resolvida_por,
                "resolvida_em": registro.resolvida_em,
                "registrado_por": registro.registrado_por,
                "registrado_em": registro.registrado_em,
            }
            for registro, motivo, exame in resultado.all()
        ]
