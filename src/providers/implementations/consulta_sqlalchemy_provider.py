"""Leitura da Consulta e histórico (RF018, UC012) no banco local, com SQLAlchemy."""
import json
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.audit_log import AuditLog
from ...models.exame import (
    Amostra,
    BancadaLaboratorio,
    Congelacao,
    Exame,
    MotivoNaoConformidade,
    NaoConformidade,
)
from ...models.macroscopia_processamento import Cassete, FluxoExame, Lamina
from ...models.microscopia_ihq import Laudo
from ..interfaces.consulta_provider_interface import ConsultaProviderInterface


def _resumo(exame: Exame, fluxo: Optional[FluxoExame]) -> Dict[str, Any]:
    """Campos do exame usados na lista de resultados e no cabeçalho da consulta."""
    return {
        "exame_id": exame.id,
        "numero_interno": exame.numero_interno,
        "tipo": exame.tipo,
        "codigo_solicitacao": exame.codigo_solicitacao,
        "prontuario": exame.prontuario,
        "origem": exame.origem,
        "unidade": exame.unidade,
        "urgente": bool(exame.urgente),
        # O fluxo das filas guarda a etapa mais detalhada (ex.: AGUARDANDO_PROCESSAMENTO).
        "etapa_atual": fluxo.etapa_atual if fluxo is not None else exame.etapa_atual,
        "recebido_em": exame.recebido_em,
    }


def _decodificar(texto: Optional[str]) -> Any:
    """Decodifica o JSON gravado na auditoria; texto inválido vira None."""
    if not texto:
        return None
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return None


class ConsultaSqlalchemyProvider(ConsultaProviderInterface):
    """Implementação da consulta sobre as tabelas do recebimento, das filas e da auditoria."""

    def __init__(self, session: AsyncSession) -> None:
        """Guarda a sessão do banco local."""
        self.session = session

    async def listar_codigos_lab(self) -> List[str]:
        """Códigos de laboratório dos tipos de exame ativos."""
        resultado = await self.session.execute(
            select(BancadaLaboratorio.codigo_lab).where(
                BancadaLaboratorio.ativo.is_(True), BancadaLaboratorio.deleted_at.is_(None)
            )
        )
        return list(resultado.scalars())

    async def buscar_exames(
        self,
        numeros_internos: Sequence[str] = (),
        codigos_solicitacao: Sequence[str] = (),
        prontuarios: Sequence[str] = (),
        limite: int = 100,
    ) -> List[Dict[str, Any]]:
        """Exames ativos que casam com algum critério, do mais recente ao mais antigo."""
        condicoes = []
        if numeros_internos:
            condicoes.append(Exame.numero_interno.in_(list(numeros_internos)))
        if codigos_solicitacao:
            condicoes.append(Exame.codigo_solicitacao.in_(list(codigos_solicitacao)))
        if prontuarios:
            condicoes.append(Exame.prontuario.in_(list(prontuarios)))
        if not condicoes:
            return []
        resultado = await self.session.execute(
            select(Exame, FluxoExame)
            .outerjoin(FluxoExame, FluxoExame.exame_id == Exame.id)
            .where(Exame.deleted_at.is_(None), or_(*condicoes))
            .order_by(Exame.recebido_em.desc(), Exame.id.desc())
            .limit(limite)
        )
        return [_resumo(exame, fluxo) for exame, fluxo in resultado.all()]

    async def listar_recentes(self, limite: int = 50) -> List[Dict[str, Any]]:
        """Exames ativos do mais recente ao mais antigo, para a lista inicial da Consulta."""
        resultado = await self.session.execute(
            select(Exame, FluxoExame)
            .outerjoin(FluxoExame, FluxoExame.exame_id == Exame.id)
            .where(Exame.deleted_at.is_(None))
            .order_by(Exame.recebido_em.desc(), Exame.id.desc())
            .limit(limite)
        )
        return [_resumo(exame, fluxo) for exame, fluxo in resultado.all()]

    async def _amostras_com_materiais(self, exame_id: int) -> List[Dict[str, Any]]:
        """Árvore frasco → blocos (cassetes) → lâminas do exame."""
        amostras = (
            await self.session.execute(
                select(Amostra)
                .where(Amostra.exame_id == exame_id, Amostra.deleted_at.is_(None))
                .order_by(Amostra.numero_amostra)
            )
        ).scalars().all()
        cassetes = (
            await self.session.execute(
                select(Cassete).where(Cassete.exame_id == exame_id).order_by(Cassete.codigo)
            )
        ).scalars().all()
        laminas = (
            await self.session.execute(
                select(Lamina).where(Lamina.exame_id == exame_id).order_by(Lamina.codigo)
            )
        ).scalars().all()

        laminas_por_cassete: Dict[int, List[Dict[str, Any]]] = {}
        for lamina in laminas:
            laminas_por_cassete.setdefault(lamina.cassete_id, []).append(
                {"codigo": lamina.codigo, "coloracao": lamina.coloracao, "situacao": lamina.situacao}
            )
        cassetes_por_amostra: Dict[int, List[Dict[str, Any]]] = {}
        for cassete in cassetes:
            cassetes_por_amostra.setdefault(cassete.amostra_numero, []).append(
                {
                    "codigo": cassete.codigo,
                    "fragmentos": cassete.fragmentos,
                    "laminas": laminas_por_cassete.get(cassete.id, []),
                }
            )
        return [
            {
                "numero_amostra": amostra.numero_amostra,
                "sigla_exame": amostra.sigla_exame,
                "descricao": amostra.descricao_informada or amostra.descricao_material,
                "cassetes": cassetes_por_amostra.get(amostra.numero_amostra, []),
            }
            for amostra in amostras
        ]

    async def _nao_conformidades(self, exame: Exame) -> List[Dict[str, Any]]:
        """Não conformidades do exame: as dele e as da solicitação para o mesmo tipo."""
        resultado = await self.session.execute(
            select(NaoConformidade, MotivoNaoConformidade.descricao)
            .join(MotivoNaoConformidade, MotivoNaoConformidade.id == NaoConformidade.motivo_id)
            .where(
                NaoConformidade.deleted_at.is_(None),
                or_(
                    NaoConformidade.exame_id == exame.id,
                    (NaoConformidade.codigo_solicitacao == exame.codigo_solicitacao)
                    & (NaoConformidade.tipo_exame == exame.tipo),
                ),
            )
            .order_by(NaoConformidade.registrado_em, NaoConformidade.id)
        )
        return [
            {
                "id": registro.id,
                "acao": registro.acao,
                "motivo": motivo,
                "situacao": registro.situacao,
                "resolvida_em": registro.resolvida_em,
                "registrado_por": registro.registrado_por,
                "registrado_em": registro.registrado_em,
            }
            for registro, motivo in resultado.all()
        ]

    async def _eventos(self, exame_id: int) -> List[Dict[str, Any]]:
        """Registros de auditoria do exame, do mais antigo ao mais recente."""
        resultado = await self.session.execute(
            select(AuditLog)
            .where(AuditLog.recurso == f"exame:{exame_id}")
            .order_by(AuditLog.created_at, AuditLog.id)
        )
        return [
            {
                "momento": log.created_at,
                "usuario": log.usuario,
                "acao": log.acao,
                "dados_novos": _decodificar(log.dados_novos),
            }
            for log in resultado.scalars()
        ]

    async def _vinculo(self, exame_id: Optional[int]) -> Optional[Dict[str, Any]]:
        """Nº interno e tipo do exame vinculado, ou None."""
        if exame_id is None:
            return None
        vinculado = await self.session.get(Exame, exame_id)
        if vinculado is None or vinculado.deleted_at is not None:
            return None
        return {"exame_id": vinculado.id, "numero_interno": vinculado.numero_interno, "tipo": vinculado.tipo}

    async def obter_exame(self, exame_id: int) -> Optional[Dict[str, Any]]:
        """Exame com fluxo, congelação (sem o texto do laudo), árvore, vínculos e histórico."""
        linha = (
            await self.session.execute(
                select(Exame, FluxoExame)
                .outerjoin(FluxoExame, FluxoExame.exame_id == Exame.id)
                .where(Exame.id == exame_id, Exame.deleted_at.is_(None))
            )
        ).first()
        if linha is None:
            return None
        exame, fluxo = linha

        congelacao = (
            await self.session.execute(select(Congelacao).where(Congelacao.exame_id == exame.id))
        ).scalar_one_or_none()
        laudo = (
            await self.session.execute(
                select(Laudo)
                .where(Laudo.exame_id == exame.id, Laudo.deleted_at.is_(None))
                .order_by(Laudo.id.desc())
            )
        ).scalars().first()
        derivados = (
            await self.session.execute(
                select(Exame)
                .where(Exame.exame_origem_id == exame.id, Exame.deleted_at.is_(None))
                .order_by(Exame.id)
            )
        ).scalars().all()

        return {
            **_resumo(exame, fluxo),
            "recebido_por": exame.recebido_por,
            "externo": bool(exame.externo),
            "referencia_hp": exame.referencia_hp,
            "referencia_externa": exame.referencia_externa,
            "fluxo": None
            if fluxo is None
            else {
                "etapa": fluxo.etapa_atual,
                "chegou_setor_em": fluxo.chegou_setor_em,
                "recebido_setor_por": fluxo.recebido_setor_por,
                "responsavel_usuario": fluxo.responsavel_usuario,
            },
            # O texto do laudo nunca sai daqui: a Recepção só vê o estágio (UC012).
            "congelacao": None
            if congelacao is None
            else {
                "residente_id": congelacao.residente_id,
                "patologista_id": congelacao.patologista_id,
                "tem_laudo_texto": bool((congelacao.laudo_texto or "").strip()),
                "laudo_copiado_aghu": bool(congelacao.laudo_copiado_aghu),
                "laudo_copiado_em": congelacao.laudo_copiado_em,
                "concluido_em": congelacao.concluido_em,
            },
            "laudo": None
            if laudo is None
            else {
                "situacao": laudo.situacao,
                "patologista": laudo.patologista,
                "tem_laudo_texto": bool((laudo.texto or "").strip()),
                "laudo_copiado_aghu": bool(laudo.laudo_copiado_aghu),
                "aprovado_em": laudo.aprovado_em,
            },
            "liberado_em": exame.liberado_em,
            "amostras": await self._amostras_com_materiais(exame.id),
            "exame_origem": await self._vinculo(exame.exame_origem_id),
            "exames_derivados": [
                {"exame_id": item.id, "numero_interno": item.numero_interno, "tipo": item.tipo}
                for item in derivados
            ],
            "nao_conformidades": await self._nao_conformidades(exame),
            "eventos": await self._eventos(exame.id),
        }
