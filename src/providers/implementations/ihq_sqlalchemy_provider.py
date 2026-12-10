"""Persistência da Imuno-histoquímica (IHQ - RF013, UC017) no banco local."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.exame import (
    ETAPA_CANCELADO,
    ETAPA_ESTORNADO,
    ETAPA_IHQ,
    ETAPA_MICROSCOPIA,
    ETAPA_RECEPCAO,
    Exame,
)
from ...models.macroscopia_processamento import Cassete, FluxoExame
from ...models.microscopia_ihq import (
    Anticorpo,
    IHQ_A_FAZER,
    IHQ_EM_ANDAMENTO,
    IHQ_LAMINAS_PRONTAS,
    MOV_ENCAMINHAMENTO,
    Movimentacao,
    PedidoComplemento,
    RodadaIhq,
    RodadaIhqAnticorpo,
    RodadaIhqBloco,
    COMPLEMENTO_REDE_TERCEIRIZADA,
)
from ..interfaces.ihq_provider_interface import IhqProviderInterface

TIPO_IHQ = "IHQ"


class IhqSqlalchemyProvider(IhqProviderInterface):
    """Implementação da rotina técnica de IHQ com SQLAlchemy."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def listar_anticorpos(self) -> List[Dict[str, Any]]:
        res = await self.session.execute(
            select(Anticorpo)
            .where(Anticorpo.ativo.is_(True), Anticorpo.deleted_at.is_(None))
            .order_by(Anticorpo.nome)
        )
        return [{"id": a.id, "nome": a.nome} for a in res.scalars().all()]

    async def _garantir_rodada_aberta(self, exame_id: int, usuario: str, momento: datetime) -> RodadaIhq:
        res = await self.session.execute(
            select(RodadaIhq)
            .where(RodadaIhq.exame_id == exame_id, RodadaIhq.deleted_at.is_(None))
            .order_by(RodadaIhq.numero.desc())
        )
        rodadas = res.scalars().all()
        if not rodadas:
            rodada = RodadaIhq(
                exame_id=exame_id,
                numero=1,
                situacao=IHQ_A_FAZER,
                registrado_por=usuario,
                registrado_em=momento,
            )
            self.session.add(rodada)
            await self.session.flush()
            return rodada
        return rodadas[0]

    async def _rede_terceirizada_relacionada(
        self, exame_id: int, exame_origem_id: Optional[int]
    ) -> Optional[Dict[str, Any]]:
        ids = [exame_id] + ([exame_origem_id] if exame_origem_id else [])
        pedido = (
            await self.session.execute(
                select(PedidoComplemento)
                .where(
                    PedidoComplemento.exame_id.in_(ids),
                    PedidoComplemento.tipo == COMPLEMENTO_REDE_TERCEIRIZADA,
                    PedidoComplemento.deleted_at.is_(None),
                )
                .order_by(PedidoComplemento.id.desc())
            )
        ).scalars().first()
        if pedido is None:
            return None
        return {
            "id": pedido.id,
            "instituicao_externa": pedido.instituicao_externa,
            "descricao": pedido.descricao,
            "situacao": pedido.situacao,
            "registrado_por": pedido.registrado_por,
            "registrado_em": pedido.registrado_em,
        }

    async def _serializar_rodada(
        self,
        rodada: RodadaIhq,
        cassetes_por_id: Dict[int, Cassete],
        anticorpos_por_id: Dict[int, str],
    ) -> Dict[str, Any]:
        blocos = (
            await self.session.execute(
                select(RodadaIhqBloco)
                .where(RodadaIhqBloco.rodada_id == rodada.id, RodadaIhqBloco.deleted_at.is_(None))
                .order_by(RodadaIhqBloco.id)
            )
        ).scalars().all()
        anticorpos = (
            await self.session.execute(
                select(RodadaIhqAnticorpo)
                .where(RodadaIhqAnticorpo.rodada_id == rodada.id, RodadaIhqAnticorpo.deleted_at.is_(None))
                .order_by(RodadaIhqAnticorpo.id)
            )
        ).scalars().all()

        return {
            "id": rodada.id,
            "numero": rodada.numero,
            "situacao": rodada.situacao,
            "tecnico_id": rodada.tecnico_id,
            "qtde_laminas": rodada.qtde_laminas,
            "concluida_em": rodada.concluida_em,
            "registrado_por": rodada.registrado_por,
            "registrado_em": rodada.registrado_em,
            "blocos": [
                {
                    "id": b.id,
                    "cassete_id": b.cassete_id,
                    "codigo": cassetes_por_id[b.cassete_id].codigo if b.cassete_id in cassetes_por_id else None,
                    "topografia": (
                        cassetes_por_id[b.cassete_id].amostra_topografia
                        if b.cassete_id in cassetes_por_id
                        else None
                    ),
                    "identificacao": b.identificacao,
                }
                for b in blocos
            ],
            "anticorpos": [
                {
                    "id": a.id,
                    "anticorpo_id": a.anticorpo_id,
                    "nome": anticorpos_por_id.get(a.anticorpo_id, f"Anticorpo #{a.anticorpo_id}"),
                    "resultado": a.resultado,
                }
                for a in anticorpos
            ],
        }

    async def listar_fila(self) -> Dict[str, Any]:
        etapa_efetiva = func.coalesce(FluxoExame.etapa_atual, Exame.etapa_atual)
        linhas = (
            await self.session.execute(
                select(Exame, FluxoExame)
                .outerjoin(FluxoExame, FluxoExame.exame_id == Exame.id)
                .where(
                    Exame.tipo == TIPO_IHQ,
                    Exame.deleted_at.is_(None),
                    Exame.etapa_atual.not_in([ETAPA_ESTORNADO, ETAPA_CANCELADO]),
                    or_(etapa_efetiva == ETAPA_RECEPCAO, etapa_efetiva == ETAPA_IHQ),
                )
                .order_by(Exame.urgente.desc(), Exame.recebido_em, Exame.id)
            )
        ).all()

        exame_ids = [exame.id for exame, _ in linhas]
        origem_ids = [exame.exame_origem_id for exame, _ in linhas if exame.exame_origem_id]

        origens_por_id: Dict[int, Exame] = {}
        if origem_ids:
            res_orig = await self.session.execute(select(Exame).where(Exame.id.in_(origem_ids)))
            origens_por_id = {e.id: e for e in res_orig.scalars().all()}

        rodadas_por_exame: Dict[int, RodadaIhq] = {}
        contagem_blocos: Dict[int, int] = {}
        contagem_anticorpos: Dict[int, int] = {}
        nomes_anticorpos_por_rodada: Dict[int, List[str]] = {}
        if exame_ids:
            res_rodadas = await self.session.execute(
                select(RodadaIhq)
                .where(RodadaIhq.exame_id.in_(exame_ids), RodadaIhq.deleted_at.is_(None))
                .order_by(RodadaIhq.numero.desc())
            )
            for r in res_rodadas.scalars().all():
                if r.exame_id not in rodadas_por_exame:
                    rodadas_por_exame[r.exame_id] = r

            rodada_ids = [r.id for r in rodadas_por_exame.values()]
            if rodada_ids:
                res_b = await self.session.execute(
                    select(RodadaIhqBloco.rodada_id, func.count())
                    .where(RodadaIhqBloco.rodada_id.in_(rodada_ids), RodadaIhqBloco.deleted_at.is_(None))
                    .group_by(RodadaIhqBloco.rodada_id)
                )
                contagem_blocos = dict(res_b.all())
                res_a = await self.session.execute(
                    select(RodadaIhqAnticorpo.rodada_id, Anticorpo.nome)
                    .join(Anticorpo, Anticorpo.id == RodadaIhqAnticorpo.anticorpo_id)
                    .where(
                        RodadaIhqAnticorpo.rodada_id.in_(rodada_ids),
                        RodadaIhqAnticorpo.deleted_at.is_(None),
                    )
                    .order_by(RodadaIhqAnticorpo.id)
                )
                for r_id, nome_a in res_a.all():
                    nomes_anticorpos_por_rodada.setdefault(r_id, []).append(nome_a)
                    contagem_anticorpos[r_id] = contagem_anticorpos.get(r_id, 0) + 1

        # Pedidos de rede terceirizada relacionados ao IHQ ou ao HP de origem
        ids_rede = list(set(exame_ids + origem_ids))
        rede_por_exame: Dict[int, str] = {}
        if ids_rede:
            res_rede = await self.session.execute(
                select(PedidoComplemento)
                .where(
                    PedidoComplemento.exame_id.in_(ids_rede),
                    PedidoComplemento.tipo == COMPLEMENTO_REDE_TERCEIRIZADA,
                    PedidoComplemento.deleted_at.is_(None),
                )
            )
            for p in res_rede.scalars().all():
                rede_por_exame[p.exame_id] = p.instituicao_externa or "Rede terceirizada"

        a_receber: List[Dict[str, Any]] = []
        fila: List[Dict[str, Any]] = []

        for exame, fluxo in linhas:
            etapa = fluxo.etapa_atual if fluxo is not None else exame.etapa_atual
            origem = origens_por_id.get(exame.exame_origem_id) if exame.exame_origem_id else None
            hp_ref = (
                origem.numero_interno
                if origem
                else (exame.referencia_hp or exame.referencia_externa or "Sem vínculo HP")
            )
            rede = rede_por_exame.get(exame.id) or (
                rede_por_exame.get(exame.exame_origem_id) if exame.exame_origem_id else None
            )

            if etapa == ETAPA_RECEPCAO:
                a_receber.append(
                    {
                        "exame_id": exame.id,
                        "numero_interno": exame.numero_interno,
                        "codigo_solicitacao": exame.codigo_solicitacao,
                        "prontuario": exame.prontuario,
                        "origem": exame.origem,
                        "urgente": bool(exame.urgente),
                        "hp_origem": hp_ref,
                        "recebido_em": exame.recebido_em,
                        "recebido_por": exame.recebido_por,
                    }
                )
            else:
                rodada = rodadas_por_exame.get(exame.id)
                qtd_b = contagem_blocos.get(rodada.id, 0) if rodada else 0
                qtd_a = contagem_anticorpos.get(rodada.id, 0) if rodada else 0
                anticorpos_nomes = nomes_anticorpos_por_rodada.get(rodada.id, []) if rodada else []
                pedido_posterior = bool(origem and (origem.arquivado_em is not None or origem.liberado_em is not None))
                fila.append(
                    {
                        "exame_id": exame.id,
                        "numero_interno": exame.numero_interno,
                        "codigo_solicitacao": exame.codigo_solicitacao,
                        "prontuario": exame.prontuario,
                        "origem": exame.origem,
                        "urgente": bool(exame.urgente),
                        "externo": bool(exame.externo),
                        "pedido_posterior": pedido_posterior,
                        "hp_origem": hp_ref,
                        "hp_origem_id": exame.exame_origem_id,
                        "rodada_numero": rodada.numero if rodada else 1,
                        "situacao": rodada.situacao if rodada else IHQ_A_FAZER,
                        "tecnico_id": rodada.tecnico_id if rodada else None,
                        "qtde_laminas": rodada.qtde_laminas if rodada else None,
                        "qtde_blocos": qtd_b,
                        "qtde_anticorpos": qtd_a,
                        "anticorpos_nomes": anticorpos_nomes,
                        "envio_rede": rede,
                        "chegou_em": fluxo.chegou_setor_em if fluxo else exame.recebido_em,
                        "responsavel_usuario": fluxo.responsavel_usuario if fluxo else None,
                    }
                )

        return {"a_receber": a_receber, "fila": fila}

    async def confirmar_chegada(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None or exame.tipo != TIPO_IHQ:
            raise LookupError("Exame IHQ não encontrado.")
        if exame.etapa_atual != ETAPA_RECEPCAO:
            raise ValueError("Exame IHQ não está aguardando chegada na IHQ.")

        try:
            exame.etapa_atual = ETAPA_IHQ
            fluxo = (
                await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
            ).scalar_one_or_none()
            if fluxo is None:
                fluxo = FluxoExame(
                    exame_id=exame_id,
                    etapa_atual=ETAPA_IHQ,
                    chegou_setor_em=momento,
                    recebido_setor_por=usuario,
                )
                self.session.add(fluxo)
            else:
                fluxo.etapa_atual = ETAPA_IHQ
                fluxo.chegou_setor_em = momento
                fluxo.recebido_setor_por = usuario
                fluxo.responsavel_usuario = None

            await self._garantir_rodada_aberta(exame_id, usuario, momento)
            self.session.add(
                Movimentacao(
                    exame_id=exame_id,
                    tipo=MOV_ENCAMINHAMENTO,
                    etapa_origem=ETAPA_RECEPCAO,
                    etapa_destino=ETAPA_IHQ,
                    registrado_por=usuario,
                    registrado_em=momento,
                    recebido_por=usuario,
                    recebido_em=momento,
                )
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        return {"exame_id": exame_id, "numero_interno": exame.numero_interno, "etapa_atual": ETAPA_IHQ}

    async def obter_detalhe(self, exame_id: int) -> Optional[Dict[str, Any]]:
        exame = (
            await self.session.execute(
                select(Exame).where(Exame.id == exame_id, Exame.tipo == TIPO_IHQ, Exame.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        if exame is None:
            return None

        fluxo = (
            await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
        ).scalar_one_or_none()

        origem = await self.session.get(Exame, exame.exame_origem_id) if exame.exame_origem_id else None
        cassetes_hp: List[Cassete] = []
        if origem is not None:
            cassetes_hp = (
                await self.session.execute(
                    select(Cassete).where(Cassete.exame_id == origem.id).order_by(Cassete.codigo)
                )
            ).scalars().all()
        cassetes_por_id = {c.id: c for c in cassetes_hp}

        res_ant = await self.session.execute(select(Anticorpo).where(Anticorpo.deleted_at.is_(None)))
        todos_anticorpos = res_ant.scalars().all()
        anticorpos_por_id = {a.id: a.nome for a in todos_anticorpos}

        rodadas_db = (
            await self.session.execute(
                select(RodadaIhq)
                .where(RodadaIhq.exame_id == exame_id, RodadaIhq.deleted_at.is_(None))
                .order_by(RodadaIhq.numero.desc())
            )
        ).scalars().all()
        rodadas = [
            await self._serializar_rodada(r, cassetes_por_id, anticorpos_por_id) for r in rodadas_db
        ]

        return {
            "exame_id": exame.id,
            "numero_interno": exame.numero_interno,
            "tipo": exame.tipo,
            "codigo_solicitacao": exame.codigo_solicitacao,
            "prontuario": exame.prontuario,
            "origem": exame.origem,
            "especialidade": exame.especialidade,
            "unidade": exame.unidade,
            "urgente": bool(exame.urgente),
            "externo": bool(exame.externo),
            "caminho_externo": exame.caminho_externo,
            "etapa_atual": fluxo.etapa_atual if fluxo else exame.etapa_atual,
            "recebido_sem_material": exame.exame_origem_id is not None and not exame.externo,
            "recebido_por": exame.recebido_por,
            "recebido_em": exame.recebido_em,
            "referencia_hp": exame.referencia_hp,
            "referencia_externa": exame.referencia_externa,
            "exame_origem": (
                {
                    "exame_id": origem.id,
                    "numero_interno": origem.numero_interno,
                    "etapa_atual": origem.etapa_atual,
                }
                if origem
                else None
            ),
            "cassetes_hp": [
                {
                    "id": c.id,
                    "codigo": c.codigo,
                    "amostra_numero": c.amostra_numero,
                    "topografia": c.amostra_topografia,
                    "fragmentos": c.fragmentos,
                }
                for c in cassetes_hp
            ],
            "rede_terceirizada": await self._rede_terceirizada_relacionada(
                exame.id, exame.exame_origem_id
            ),
            "rodadas": rodadas,
            "catalogo_anticorpos": [
                {"id": a.id, "nome": a.nome} for a in sorted(todos_anticorpos, key=lambda x: x.nome) if a.ativo
            ],
        }

    async def salvar_rodada(
        self, exame_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None or exame.tipo != TIPO_IHQ:
            raise LookupError("Exame IHQ não encontrado.")

        try:
            rodada = await self._garantir_rodada_aberta(exame_id, usuario, momento)
            if rodada.situacao == IHQ_LAMINAS_PRONTAS:
                raise ValueError("A rodada atual já está com lâminas prontas.")

            if "tecnico_id" in dados:
                rodada.tecnico_id = dados["tecnico_id"]
            if "qtde_laminas" in dados:
                rodada.qtde_laminas = dados["qtde_laminas"]

            if "blocos" in dados:
                existentes = (
                    await self.session.execute(
                        select(RodadaIhqBloco).where(
                            RodadaIhqBloco.rodada_id == rodada.id,
                            RodadaIhqBloco.deleted_at.is_(None),
                        )
                    )
                ).scalars().all()
                for b in existentes:
                    b.deleted_at = momento

                for bloco in dados["blocos"]:
                    cassete_id = bloco.get("cassete_id")
                    identificacao = (bloco.get("identificacao") or "").strip() or None
                    if cassete_id is not None:
                        cassete = await self.session.get(Cassete, cassete_id)
                        if cassete is None or (
                            cassete.exame_id != exame.exame_origem_id and cassete.exame_id != exame.id
                        ):
                            raise ValueError(f"Cassete {cassete_id} inválido para este exame.")
                        if not identificacao:
                            identificacao = cassete.codigo
                    elif not identificacao:
                        raise ValueError("Informe o bloco do HP ou a identificação do bloco.")
                    self.session.add(
                        RodadaIhqBloco(
                            rodada_id=rodada.id,
                            cassete_id=cassete_id,
                            identificacao=identificacao,
                        )
                    )

            if "anticorpo_ids" in dados:
                novos_ids = list(dict.fromkeys(dados["anticorpo_ids"]))
                if novos_ids:
                    validos = (
                        await self.session.execute(
                            select(Anticorpo.id).where(
                                Anticorpo.id.in_(novos_ids),
                                Anticorpo.ativo.is_(True),
                                Anticorpo.deleted_at.is_(None),
                            )
                        )
                    ).scalars().all()
                    if len(validos) != len(novos_ids):
                        raise ValueError("Um ou mais anticorpos selecionados são inválidos.")

                existentes_ant = (
                    await self.session.execute(
                        select(RodadaIhqAnticorpo).where(
                            RodadaIhqAnticorpo.rodada_id == rodada.id,
                            RodadaIhqAnticorpo.deleted_at.is_(None),
                        )
                    )
                ).scalars().all()
                por_ant_id = {a.anticorpo_id: a for a in existentes_ant}
                for ant in existentes_ant:
                    if ant.anticorpo_id not in novos_ids:
                        ant.deleted_at = momento
                for ant_id in novos_ids:
                    if ant_id not in por_ant_id:
                        self.session.add(
                            RodadaIhqAnticorpo(rodada_id=rodada.id, anticorpo_id=ant_id)
                        )

            if rodada.situacao == IHQ_A_FAZER:
                rodada.situacao = IHQ_EM_ANDAMENTO

            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        return await self.obter_detalhe(exame_id)  # type: ignore[return-value]

    async def concluir_rodada(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None or exame.tipo != TIPO_IHQ:
            raise LookupError("Exame IHQ não encontrado.")

        rodada = (
            await self.session.execute(
                select(RodadaIhq)
                .where(RodadaIhq.exame_id == exame_id, RodadaIhq.deleted_at.is_(None))
                .order_by(RodadaIhq.numero.desc())
            )
        ).scalars().first()
        if rodada is None:
            raise ValueError("Nenhuma rodada de IHQ iniciada.")
        if rodada.situacao == IHQ_LAMINAS_PRONTAS:
            raise ValueError("A rodada atual já está concluída.")

        blocos_qtd = await self.session.scalar(
            select(func.count()).where(
                RodadaIhqBloco.rodada_id == rodada.id, RodadaIhqBloco.deleted_at.is_(None)
            )
        )
        anticorpos_qtd = await self.session.scalar(
            select(func.count()).where(
                RodadaIhqAnticorpo.rodada_id == rodada.id, RodadaIhqAnticorpo.deleted_at.is_(None)
            )
        )
        faltando = []
        if not blocos_qtd:
            faltando.append("blocos do HP")
        if not anticorpos_qtd:
            faltando.append("anticorpos do painel")
        if not rodada.tecnico_id:
            faltando.append("responsável técnico")
        if not rodada.qtde_laminas or rodada.qtde_laminas < 1:
            faltando.append("quantidade de lâminas")
        if faltando:
            raise ValueError(f"Para concluir a rotina da IHQ, informe: {', '.join(faltando)}.")

        try:
            rodada.situacao = IHQ_LAMINAS_PRONTAS
            rodada.concluida_em = momento
            exame.etapa_atual = ETAPA_MICROSCOPIA

            fluxo = (
                await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
            ).scalar_one_or_none()
            if fluxo is None:
                fluxo = FluxoExame(
                    exame_id=exame_id,
                    etapa_atual=ETAPA_MICROSCOPIA,
                    chegou_setor_em=momento,
                    recebido_setor_por=usuario,
                    badge_texto="Laudo IHQ",
                    badge_cor="blue",
                )
                self.session.add(fluxo)
            else:
                fluxo.etapa_atual = ETAPA_MICROSCOPIA
                fluxo.chegou_setor_em = momento
                fluxo.recebido_setor_por = usuario
                fluxo.responsavel_usuario = None
                fluxo.badge_texto = "Laudo IHQ"
                fluxo.badge_cor = "blue"

            self.session.add(
                Movimentacao(
                    exame_id=exame_id,
                    tipo=MOV_ENCAMINHAMENTO,
                    etapa_origem=ETAPA_IHQ,
                    etapa_destino=ETAPA_MICROSCOPIA,
                    registrado_por=usuario,
                    registrado_em=momento,
                    recebido_por=usuario,
                    recebido_em=momento,
                    observacao=f"Rodada {rodada.numero} concluída ({rodada.qtde_laminas} lâminas).",
                )
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        return await self.obter_detalhe(exame_id)  # type: ignore[return-value]
