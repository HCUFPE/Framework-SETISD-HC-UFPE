"""Persistência da Congelação (RF024, UC014) no banco local, com SQLAlchemy."""
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.exame import Amostra, Congelacao, Exame
from ..interfaces.congelacao_provider_interface import CongelacaoProviderInterface

TIPO_CO = "CO"


def _congelacao_para_dict(exame: Exame, congelacao: Congelacao) -> Dict[str, Any]:
    """Junta os dados do exame CO e da sua congelação em um dicionário."""
    return {
        "exame_id": exame.id,
        "numero_interno": exame.numero_interno,
        "codigo_solicitacao": exame.codigo_solicitacao,
        "prontuario": exame.prontuario,
        "origem": exame.origem,
        "unidade": exame.unidade,
        "urgente": exame.urgente,
        "etapa_atual": exame.etapa_atual,
        "recebido_por": exame.recebido_por,
        "recebido_em": exame.recebido_em,
        "residente_id": congelacao.residente_id,
        "patologista_id": congelacao.patologista_id,
        "qtde_laminas": congelacao.qtde_laminas,
        "laudo_texto": congelacao.laudo_texto,
        "laudo_copiado_aghu": bool(congelacao.laudo_copiado_aghu),
        "laudo_copiado_por": congelacao.laudo_copiado_por,
        "laudo_copiado_em": congelacao.laudo_copiado_em,
        "concluido_em": congelacao.concluido_em,
    }


class CongelacaoSqlalchemyProvider(CongelacaoProviderInterface):
    """Implementação da congelação sobre as tabelas `exames`, `congelacoes` e `amostras`."""

    def __init__(self, session: AsyncSession) -> None:
        """Guarda a sessão do banco local."""
        self.session = session

    async def _buscar(self, exame_id: int) -> Optional[tuple]:
        """Retorna o par (exame, congelação) do CO ativo, ou None."""
        resultado = await self.session.execute(
            select(Exame, Congelacao)
            .join(Congelacao, Congelacao.exame_id == Exame.id)
            .where(Exame.id == exame_id, Exame.tipo == TIPO_CO, Exame.deleted_at.is_(None))
        )
        return resultado.first()

    async def _amostras(self, exame_id: int) -> List[Dict[str, Any]]:
        """Amostras do exame, com o material copiado do AGHU no recebimento."""
        resultado = await self.session.execute(
            select(Amostra)
            .where(Amostra.exame_id == exame_id, Amostra.deleted_at.is_(None))
            .order_by(Amostra.numero_amostra)
        )
        return [
            {
                "numero_amostra": amostra.numero_amostra,
                "sigla_exame": amostra.sigla_exame,
                "descricao_material": amostra.descricao_material,
                "descricao_informada": amostra.descricao_informada,
            }
            for amostra in resultado.scalars()
        ]

    async def listar_fila(self, etapa: str) -> List[Dict[str, Any]]:
        """Lista os CO ativos na etapa, do recebido há mais tempo ao mais novo."""
        resultado = await self.session.execute(
            select(Exame, Congelacao)
            .join(Congelacao, Congelacao.exame_id == Exame.id)
            .where(
                Exame.tipo == TIPO_CO,
                Exame.etapa_atual == etapa,
                Exame.deleted_at.is_(None),
                Congelacao.concluido_em.is_(None),
            )
            .order_by(Exame.recebido_em, Exame.id)
        )
        return [_congelacao_para_dict(exame, congelacao) for exame, congelacao in resultado.all()]

    async def obter(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """Retorna o CO com a congelação e as amostras, ou None."""
        linha = await self._buscar(exame_id)
        if linha is None:
            return None
        exame, congelacao = linha
        return {**_congelacao_para_dict(exame, congelacao), "amostras": await self._amostras(exame.id)}

    async def salvar(
        self, exame_id: int, alteracoes: Dict[str, Any], etapa_atual: Optional[str] = None
    ) -> Dict[str, Any]:
        """Grava as alterações e a etapa numa transação e devolve o CO atualizado."""
        linha = await self._buscar(exame_id)
        if linha is None:
            raise LookupError(f"Congelação do exame {exame_id} não encontrada.")
        exame, congelacao = linha
        try:
            for campo, valor in alteracoes.items():
                setattr(congelacao, campo, valor)
            if etapa_atual is not None:
                exame.etapa_atual = etapa_atual
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return await self.obter(exame_id)  # type: ignore[return-value]
