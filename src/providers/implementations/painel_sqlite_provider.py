"""Provider SQLAlchemy assíncrono do Painel da Coordenação (somente leitura)."""

import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.ap_caso_etapa import ApCasoEtapa
from ...models.ap_reception import ApCaso, ApSolicitacao
from ..interfaces.painel_provider_interface import PainelProviderInterface


def _urgente(payload: str | None) -> bool:
    """Extrai apenas a marca de urgência do payload do caso, descartando o restante."""
    try:
        return bool(json.loads(payload or "{}").get("urgente"))
    except (ValueError, AttributeError):
        return False


class PainelSqliteProvider(PainelProviderInterface):
    """Lê `ap_casos` e `ap_casos_etapa`. De `ap_solicitacoes` (dados do paciente) só faz um COUNT."""

    def __init__(self, session: AsyncSession):
        """Usa a sessão local da aplicação, sem abrir transação de escrita."""
        self.session = session

    async def listar_casos(self) -> list[dict[str, Any]]:
        """Projeta só número, tipo, status e urgência de cada caso."""
        resultado = await self.session.execute(
            select(ApCaso.numero_interno, ApCaso.tipo_exame, ApCaso.status, ApCaso.payload)
        )
        return [
            {"numeroInterno": numero, "tipoExame": tipo, "status": status, "urgente": _urgente(payload)}
            for numero, tipo, status, payload in resultado.all()
        ]

    async def listar_ocorrencias(self) -> list[dict[str, Any]]:
        """Lista as ocorrências em ordem de caso e sequência, sem responsáveis nem observações."""
        resultado = await self.session.execute(
            select(
                ApCasoEtapa.caso_numero,
                ApCasoEtapa.etapa,
                ApCasoEtapa.sequencia,
                ApCasoEtapa.status,
                ApCasoEtapa.iniciada_em,
                ApCasoEtapa.concluida_em,
                ApCasoEtapa.criado_em,
                ApCasoEtapa.codigo_interno_ihq,
            ).order_by(ApCasoEtapa.caso_numero, ApCasoEtapa.sequencia)
        )
        return [
            {
                "casoNumero": caso, "etapa": etapa, "sequencia": sequencia, "status": status,
                "iniciadaEm": iniciada, "concluidaEm": concluida, "criadoEm": criado,
                "codigoInternoIhq": codigo_ihq,
            }
            for caso, etapa, sequencia, status, iniciada, concluida, criado, codigo_ihq in resultado.all()
        ]

    async def contar_solicitacoes_aguardando(self) -> int:
        """Mesma regra do contador do menu: códigos AGHU distintos em AGUARDANDO_RECEBIMENTO."""
        resultado = await self.session.execute(
            select(func.count(func.distinct(ApSolicitacao.codigo_solicitacao))).where(
                ApSolicitacao.situacao_recepcao == "AGUARDANDO_RECEBIMENTO"
            )
        )
        return int(resultado.scalar_one())
