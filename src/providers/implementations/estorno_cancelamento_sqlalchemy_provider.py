"""Estorno do recebimento e cancelamento do exame (UC004, UC010) no banco local, com SQLAlchemy."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.exame import (
    ETAPA_CANCELADO,
    ETAPA_ESTORNADO,
    MOTIVO_OUTRA,
    Congelacao,
    Exame,
    MotivoNaoConformidade,
    NaoConformidade,
)
from ...models.macroscopia_processamento import FluxoExame
from ...models.usuario import Usuario
from ..interfaces.estorno_cancelamento_provider_interface import EstornoCancelamentoProviderInterface


class EstornoCancelamentoSqlalchemyProvider(EstornoCancelamentoProviderInterface):
    """Implementação sobre exames, fluxo, congelações e não conformidades."""

    def __init__(self, session: AsyncSession) -> None:
        """Guarda a sessão do banco local."""
        self.session = session

    async def obter_exame(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """Exame, onde ele está no fluxo e os estornos e cancelamentos já registrados."""
        linha = (
            await self.session.execute(
                select(Exame, FluxoExame.etapa_atual, Congelacao)
                .outerjoin(FluxoExame, FluxoExame.exame_id == Exame.id)
                .outerjoin(Congelacao, Congelacao.exame_id == Exame.id)
                .where(Exame.id == exame_id, Exame.deleted_at.is_(None))
            )
        ).first()
        if linha is None:
            return None
        exame, etapa_fluxo, congelacao = linha
        registros = await self.session.execute(
            select(NaoConformidade, MotivoNaoConformidade.descricao)
            .join(MotivoNaoConformidade, MotivoNaoConformidade.id == NaoConformidade.motivo_id)
            .where(NaoConformidade.exame_id == exame.id, NaoConformidade.deleted_at.is_(None))
            .order_by(NaoConformidade.id)
        )
        return {
            "id": exame.id,
            "numero_interno": exame.numero_interno,
            "tipo": exame.tipo,
            "codigo_solicitacao": exame.codigo_solicitacao,
            "etapa_atual": exame.etapa_atual,
            "caminho_externo": exame.caminho_externo,
            "recebido_por": exame.recebido_por,
            "recebido_em": exame.recebido_em,
            "etapa_fluxo": etapa_fluxo,
            "congelacao_iniciada": bool(
                congelacao is not None
                and (congelacao.residente_id or congelacao.patologista_id or congelacao.qtde_laminas or congelacao.laudo_texto)
            ),
            "congelacao_concluida": bool(congelacao is not None and congelacao.concluido_em),
            "tem_laudo": bool(congelacao is not None and (congelacao.laudo_texto or "").strip()),
            "nao_conformidades": [
                {
                    "id": registro.id,
                    "acao": registro.acao,
                    "motivo": motivo,
                    "detalhamento": registro.detalhamento,
                    "situacao": registro.situacao,
                    "registrado_por": registro.registrado_por,
                    "registrado_em": registro.registrado_em,
                }
                for registro, motivo in registros.all()
            ],
        }

    async def garantir_motivos(self, descricoes: List[str]) -> List[Dict[str, Any]]:
        """Motivos na ordem pedida; cria inativos os que faltarem."""
        resultado = await self.session.execute(
            select(MotivoNaoConformidade).where(
                MotivoNaoConformidade.descricao.in_(descricoes),
                MotivoNaoConformidade.deleted_at.is_(None),
            )
        )
        por_descricao = {motivo.descricao: motivo for motivo in resultado.scalars()}
        faltando = [descricao for descricao in descricoes if descricao not in por_descricao]
        if faltando:
            for descricao in faltando:
                motivo = MotivoNaoConformidade(
                    descricao=descricao, ativo=False, exige_detalhamento=descricao == MOTIVO_OUTRA
                )
                self.session.add(motivo)
                por_descricao[descricao] = motivo
            await self.session.commit()
        return [
            {
                "id": por_descricao[descricao].id,
                "descricao": descricao,
                "exige_detalhamento": bool(por_descricao[descricao].exige_detalhamento),
            }
            for descricao in descricoes
        ]

    async def obter_nome_usuario(self, login: str) -> Optional[str]:
        """Nome cadastrado na Administração."""
        return await self.session.scalar(select(Usuario.nome).where(Usuario.login == login))

    async def registrar(
        self,
        exame_id: int,
        nova_etapa: str,
        nao_conformidade: Dict[str, Any],
        usuario: str,
        momento: datetime,
    ) -> Dict[str, Any]:
        """Muda a etapa só se o exame ainda estiver no fluxo e grava a não conformidade junto."""
        try:
            alterado = await self.session.execute(
                update(Exame)
                .where(
                    Exame.id == exame_id,
                    Exame.deleted_at.is_(None),
                    Exame.etapa_atual.not_in([ETAPA_ESTORNADO, ETAPA_CANCELADO]),
                )
                .values(etapa_atual=nova_etapa)
            )
            if alterado.rowcount != 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="O exame já foi estornado ou cancelado por outro usuário. Atualize a tela.",
                )
            registro = NaoConformidade(**nao_conformidade, registrado_por=usuario, registrado_em=momento)
            self.session.add(registro)
            await self.session.flush()
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return {**nao_conformidade, "id": registro.id}
