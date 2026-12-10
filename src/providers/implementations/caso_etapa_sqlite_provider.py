"""Provider SQLAlchemy assíncrono das ocorrências de etapa (`ap_casos_etapa`)."""

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ...helpers.caso_etapa_helper import STATUS_ATIVOS, etapas_para_backfill
from ...models.ap_caso_etapa import ApCasoEtapa
from ...models.ap_reception import ApCaso, ApSolicitacao
from ..interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface


def _dump(valor: Any) -> str | None:
    """Serializa responsáveis preservando acentuação."""
    return json.dumps(valor, ensure_ascii=False, separators=(",", ":")) if valor else None


def _load(valor: str | None) -> Any:
    """Desserializa responsáveis gravados como JSON."""
    return json.loads(valor) if valor else None


def _ocorrencia_payload(registro: ApCasoEtapa) -> dict[str, Any]:
    """Converte a linha no shape `CasoEtapa` de `frontend/src/types/ap.ts`, omitindo vazios."""
    payload: dict[str, Any] = {
        "id": registro.id,
        "etapa": registro.etapa,
        "sequencia": registro.sequencia,
        "status": registro.status,
        "origemExecucao": registro.origem_execucao,
        "codigoInternoIhq": registro.codigo_interno_ihq,
        "iniciadaEm": registro.iniciada_em,
        "concluidaEm": registro.concluida_em,
        "responsavelInicio": _load(registro.responsavel_inicio),
        "responsavelFim": _load(registro.responsavel_fim),
        "observacao": registro.observacao,
    }
    return {chave: valor for chave, valor in payload.items() if valor is not None}


class CasoEtapaSqliteProvider(CasoEtapaProviderInterface):
    """Persistência APP_DB; participa da transação aberta pelo controller."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def registrar_etapas(self, caso_numero: str, etapas: list[dict[str, Any]]) -> None:
        """Insere as sequências ausentes; as existentes só mudam por operações dedicadas."""
        if not etapas:
            return
        resultado = await self.session.execute(
            select(ApCasoEtapa.sequencia).where(ApCasoEtapa.caso_numero == caso_numero)
        )
        existentes = set(resultado.scalars().all())
        agora = datetime.now(timezone.utc).isoformat()
        for etapa in etapas:
            if etapa["sequencia"] in existentes:
                continue
            codigo_ihq = etapa.get("codigoInternoIhq") or etapa.get("codigo_interno_ihq")
            self.session.add(ApCasoEtapa(
                caso_numero=caso_numero,
                codigo_interno_ihq=str(codigo_ihq).strip().upper() if codigo_ihq else None,
                etapa=etapa["etapa"],
                sequencia=etapa["sequencia"],
                status=etapa["status"],
                origem_execucao=etapa.get("origemExecucao")
                or ("EXTERNA" if etapa["status"] == "CONCLUIDA_EXTERNAMENTE" else "INTERNA"),
                iniciada_em=etapa.get("iniciadaEm"),
                concluida_em=etapa.get("concluidaEm"),
                responsavel_inicio=_dump(etapa.get("responsavelInicio")),
                responsavel_fim=_dump(etapa.get("responsavelFim")),
                observacao=etapa.get("observacao"),
                criado_em=agora,
            ))
        await self.session.flush()

    async def listar_etapas(self, caso_numero: str) -> list[dict[str, Any]]:
        """Lista as ocorrências do caso por sequência."""
        resultado = await self.session.execute(
            select(ApCasoEtapa)
            .where(ApCasoEtapa.caso_numero == caso_numero)
            .order_by(ApCasoEtapa.sequencia.asc())
        )
        return [_ocorrencia_payload(registro) for registro in resultado.scalars().all()]

    async def buscar_ocorrencia_ativa(
        self, caso_numero: str, etapa: str, codigo_interno_ihq: str | None = None
    ) -> dict[str, Any] | None:
        """Retorna a ocorrência ativa mais recente da etapa, filtrando por IHQ quando informado."""
        filtros = [
            ApCasoEtapa.caso_numero == caso_numero,
            ApCasoEtapa.etapa == etapa,
            ApCasoEtapa.status.in_(STATUS_ATIVOS),
        ]
        if codigo_interno_ihq is not None:
            filtros.append(ApCasoEtapa.codigo_interno_ihq == codigo_interno_ihq.strip().upper())
        resultado = await self.session.execute(
            select(ApCasoEtapa)
            .where(*filtros)
            .order_by(ApCasoEtapa.sequencia.desc())
            .limit(1)
        )
        registro = resultado.scalar_one_or_none()
        return _ocorrencia_payload(registro) if registro else None

    async def iniciar_ocorrencia(
        self, ocorrencia_id: int, responsavel: dict[str, str], iniciada_em: str
    ) -> dict[str, Any] | None:
        """Atualização condicional: só uma chegada concorrente vence a corrida."""
        resultado = await self.session.execute(
            update(ApCasoEtapa)
            .where(ApCasoEtapa.id == ocorrencia_id, ApCasoEtapa.status == "PENDENTE")
            .values(status="EM_ANDAMENTO", iniciada_em=iniciada_em, responsavel_inicio=_dump(responsavel))
        )
        if resultado.rowcount != 1:
            return None
        registro = await self.session.get(ApCasoEtapa, ocorrencia_id)
        await self.session.refresh(registro)
        return _ocorrencia_payload(registro)

    async def concluir_ocorrencia(
        self, ocorrencia_id: int, responsavel: dict[str, str], concluida_em: str
    ) -> dict[str, Any] | None:
        """Atualização condicional: duas conclusões simultâneas não fecham a etapa duas vezes."""
        resultado = await self.session.execute(
            update(ApCasoEtapa)
            .where(ApCasoEtapa.id == ocorrencia_id, ApCasoEtapa.status == "EM_ANDAMENTO")
            .values(status="CONCLUIDA", concluida_em=concluida_em, responsavel_fim=_dump(responsavel))
        )
        if resultado.rowcount != 1:
            return None
        registro = await self.session.get(ApCasoEtapa, ocorrencia_id)
        await self.session.refresh(registro)
        return _ocorrencia_payload(registro)

    async def dispensar_ocorrencia(
        self, ocorrencia_id: int, responsavel: dict[str, str], quando: str, observacao: str
    ) -> dict[str, Any] | None:
        """Atualização condicional: só encerra se a ocorrência ainda estiver ativa."""
        resultado = await self.session.execute(
            update(ApCasoEtapa)
            .where(ApCasoEtapa.id == ocorrencia_id, ApCasoEtapa.status.in_(STATUS_ATIVOS))
            .values(status="DISPENSADA", concluida_em=quando, responsavel_fim=_dump(responsavel), observacao=observacao)
        )
        if resultado.rowcount != 1:
            return None
        registro = await self.session.get(ApCasoEtapa, ocorrencia_id)
        await self.session.refresh(registro)
        return _ocorrencia_payload(registro)

    async def abrir_ocorrencia(
        self,
        caso_numero: str,
        etapa: str,
        observacao: str | None = None,
        codigo_interno_ihq: str | None = None,
    ) -> dict[str, Any]:
        """A sequência é única por caso; um conflito concorrente vira IntegrityError (409 no router)."""
        resultado = await self.session.execute(
            select(func.max(ApCasoEtapa.sequencia)).where(ApCasoEtapa.caso_numero == caso_numero)
        )
        sequencia = (resultado.scalar_one() or 0) + 1
        codigo_ihq_limpo = codigo_interno_ihq.strip().upper() if codigo_interno_ihq else None
        await self.registrar_etapas(
            caso_numero,
            [
                {
                    "etapa": etapa,
                    "sequencia": sequencia,
                    "status": "PENDENTE",
                    "observacao": observacao,
                    "codigoInternoIhq": codigo_ihq_limpo,
                }
            ],
        )
        ocorrencia = await self.buscar_ocorrencia_ativa(
            caso_numero, etapa, codigo_interno_ihq=codigo_ihq_limpo
        )
        if ocorrencia is None:
            raise RuntimeError(f"Ocorrência {etapa} não foi criada para o caso {caso_numero}.")
        return ocorrencia

    async def listar_fila(self, etapa: str, status_excluidos: set[str]) -> list[dict[str, Any]]:
        """Uma consulta com join em caso e solicitação; sem carregar o agregado completo por caso."""
        resultado = await self.session.execute(
            select(ApCasoEtapa, ApCaso, ApSolicitacao)
            .join(ApCaso, ApCaso.numero_interno == ApCasoEtapa.caso_numero)
            .join(ApSolicitacao, ApSolicitacao.id == ApCaso.solicitacao_id)
            .where(
                ApCasoEtapa.etapa == etapa,
                ApCasoEtapa.status.in_(STATUS_ATIVOS),
                ApCaso.status.not_in(status_excluidos),
            )
            .order_by(ApCasoEtapa.caso_numero, ApCasoEtapa.sequencia.desc())
        )
        itens: dict[str, dict[str, Any]] = {}
        for ocorrencia, caso, solicitacao in resultado.all():
            if caso.numero_interno in itens:
                continue  # Mantém só a ocorrência ativa mais recente do caso.
            caso_payload = json.loads(caso.payload)
            caso_payload.update({
                "numeroInterno": caso.numero_interno,
                "tipoExame": caso.tipo_exame,
                "status": caso.status,
                "dataEntradaSap": caso.data_entrada,
            })
            solicitacao_payload = json.loads(solicitacao.payload)
            solicitacao_payload["dataSolicitacao"] = solicitacao.data_solicitacao
            itens[caso.numero_interno] = {
                "ocorrencia": _ocorrencia_payload(ocorrencia),
                "caso": caso_payload,
                "solicitacao": solicitacao_payload,
            }
        return list(itens.values())

    async def sincronizar_casos_legados(self) -> int:
        """Equivalente em runtime do backfill da migração, para bancos criados por `create_all`."""
        sem_etapas = await self.session.execute(
            select(ApCaso).where(~exists().where(ApCasoEtapa.caso_numero == ApCaso.numero_interno))
        )
        criadas = 0
        for caso in sem_etapas.scalars().all():
            payload = json.loads(caso.payload)
            etapas = etapas_para_backfill(payload, caso.status)
            await self.registrar_etapas(caso.numero_interno, etapas)
            criadas += len(etapas)
        return criadas
