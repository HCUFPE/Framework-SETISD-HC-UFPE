"""Persistência da Microscopia, Laudos, Complementos e Laudo de IHQ no banco local."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.exame import (
    ETAPA_ARQUIVO,
    ETAPA_CANCELADO,
    ETAPA_ESTORNADO,
    ETAPA_IHQ,
    ETAPA_MACROSCOPIA,
    ETAPA_MICROSCOPIA,
    ETAPA_RECEPCAO,
    Amostra,
    Exame,
    ProcedimentoHp,
)
from ...models.macroscopia_processamento import Cassete, FluxoExame, Lamina
from ...models.microscopia_ihq import (
    Anticorpo,
    COMPLEMENTO_COLORACAO_ESPECIAL,
    COMPLEMENTO_IHQ,
    COMPLEMENTO_NOVO_RECORTE,
    COMPLEMENTO_REDE_TERCEIRIZADA,
    COMPLEMENTO_REVISAO_PECA,
    Coloracao,
    IHQ_A_FAZER,
    IHQ_LAMINAS_PRONTAS,
    Laudo,
    MOV_ENCAMINHAMENTO,
    MOV_RETORNO_CORRECAO,
    MOV_RETORNO_ERRO,
    Movimentacao,
    PedidoComplemento,
    Retificacao,
    RodadaIhq,
    RodadaIhqAnticorpo,
    RodadaIhqBloco,
    SITUACAO_COMPLEMENTO_ABERTO,
    SITUACAO_COMPLEMENTO_CANCELADO,
    SITUACAO_COMPLEMENTO_CONCLUIDO,
    SITUACAO_LAUDO_APROVADO,
    SITUACAO_LAUDO_EM_ELABORACAO,
    SITUACAO_LAUDO_PRE_LAUDO,
    TIPO_LAUDO_DEFINITIVO,
)
from ...models.usuario import Usuario, UsuarioPerfil
from ..interfaces.microscopia_provider_interface import MicroscopiaProviderInterface

ETAPAS_AGUARDANDO_MICRO = ("AGUARDANDO_MICROSCOPIA",)
TIPOS_EXCLUIDOS_MICRO = ("CO",)


class MicroscopiaSqlalchemyProvider(MicroscopiaProviderInterface):
    """Implementação da Microscopia, laudos e complementos com SQLAlchemy."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def listar_coloracoes(self, somente_especiais: bool = False) -> List[Dict[str, Any]]:
        stmt = select(Coloracao).where(Coloracao.ativo.is_(True), Coloracao.deleted_at.is_(None))
        if somente_especiais:
            stmt = stmt.where(Coloracao.especial.is_(True))
        res = await self.session.execute(stmt.order_by(Coloracao.nome))
        return [
            {"id": c.id, "sigla": c.sigla, "nome": c.nome, "especial": bool(c.especial)}
            for c in res.scalars().all()
        ]

    async def listar_profissionais(self, perfis: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        stmt = (
            select(Usuario, UsuarioPerfil.perfil)
            .join(
                UsuarioPerfil,
                (UsuarioPerfil.login == Usuario.login) & UsuarioPerfil.ativo.is_(True),
            )
            .where(Usuario.ativo.is_(True))
        )
        if perfis:
            stmt = stmt.where(UsuarioPerfil.perfil.in_(perfis))
        res = await self.session.execute(stmt.order_by(Usuario.nome))
        return [
            {"login": u.login, "nome": u.nome, "perfil": perfil}
            for u, perfil in res.all()
        ]

    async def listar_fila(self) -> Dict[str, Any]:
        etapa_efetiva = func.coalesce(FluxoExame.etapa_atual, Exame.etapa_atual)
        linhas = (
            await self.session.execute(
                select(Exame, FluxoExame)
                .outerjoin(FluxoExame, FluxoExame.exame_id == Exame.id)
                .where(
                    Exame.deleted_at.is_(None),
                    Exame.tipo.not_in(TIPOS_EXCLUIDOS_MICRO),
                    Exame.etapa_atual.not_in([ETAPA_ESTORNADO, ETAPA_CANCELADO, ETAPA_ARQUIVO]),
                    or_(etapa_efetiva == "AGUARDANDO_MICROSCOPIA", etapa_efetiva == ETAPA_MICROSCOPIA),
                )
                .order_by(Exame.urgente.desc(), Exame.recebido_em, Exame.id)
            )
        ).all()

        exame_ids = [exame.id for exame, _ in linhas]
        if not exame_ids:
            return {"a_receber": [], "fila": []}

        # Laudos mais recentes por exame
        laudos_por_exame: Dict[int, Laudo] = {}
        res_laudos = await self.session.execute(
            select(Laudo)
            .where(Laudo.exame_id.in_(exame_ids), Laudo.deleted_at.is_(None))
            .order_by(Laudo.id.desc())
        )
        for laudo in res_laudos.scalars().all():
            if laudo.exame_id not in laudos_por_exame:
                laudos_por_exame[laudo.exame_id] = laudo

        # Complementos abertos por exame
        comp_por_exame: Dict[int, List[PedidoComplemento]] = {}
        res_comp = await self.session.execute(
            select(PedidoComplemento).where(
                PedidoComplemento.exame_id.in_(exame_ids),
                PedidoComplemento.situacao == SITUACAO_COMPLEMENTO_ABERTO,
                PedidoComplemento.deleted_at.is_(None),
            )
        )
        for p in res_comp.scalars().all():
            comp_por_exame.setdefault(p.exame_id, []).append(p)

        # Procedimentos e amostras para resumo do material
        res_procs = await self.session.execute(select(ProcedimentoHp))
        procs_por_id = {p.id: p.descricao for p in res_procs.scalars().all()}

        amostras_por_exame: Dict[int, List[Amostra]] = {}
        res_am = await self.session.execute(
            select(Amostra)
            .where(Amostra.exame_id.in_(exame_ids), Amostra.deleted_at.is_(None))
            .order_by(Amostra.numero_amostra)
        )
        for a in res_am.scalars().all():
            amostras_por_exame.setdefault(a.exame_id, []).append(a)

        # Contagem de lâminas e cassetes
        laminas_count = dict(
            (
                await self.session.execute(
                    select(Lamina.exame_id, func.count())
                    .where(Lamina.exame_id.in_(exame_ids))
                    .group_by(Lamina.exame_id)
                )
            ).all()
        )
        cassetes_count = dict(
            (
                await self.session.execute(
                    select(Cassete.exame_id, func.count())
                    .where(Cassete.exame_id.in_(exame_ids))
                    .group_by(Cassete.exame_id)
                )
            ).all()
        )

        # Origens para IHQ
        origem_ids = [e.exame_origem_id for e, _ in linhas if e.exame_origem_id]
        origens_por_id: Dict[int, Exame] = {}
        if origem_ids:
            origens_por_id = {
                e.id: e
                for e in (await self.session.execute(select(Exame).where(Exame.id.in_(origem_ids)))).scalars().all()
            }

        a_receber: List[Dict[str, Any]] = []
        fila: List[Dict[str, Any]] = []

        for exame, fluxo in linhas:
            etapa = fluxo.etapa_atual if fluxo is not None else exame.etapa_atual
            amostras = amostras_por_exame.get(exame.id, [])
            material = procs_por_id.get(exame.procedimento_id) or (
                amostras[0].descricao_informada or amostras[0].descricao_material or amostras[0].nome_exame
                if amostras
                else exame.tipo
            )
            qtd_laminas = laminas_count.get(exame.id, 0)
            qtd_blocos = cassetes_count.get(exame.id, 0)
            laudo = laudos_por_exame.get(exame.id)
            comps = comp_por_exame.get(exame.id, [])
            origem_exame = origens_por_id.get(exame.exame_origem_id) if exame.exame_origem_id else None

            if etapa == "AGUARDANDO_MICROSCOPIA":
                a_receber.append(
                    {
                        "exame_id": exame.id,
                        "numero_interno": exame.numero_interno,
                        "tipo": exame.tipo,
                        "codigo_solicitacao": exame.codigo_solicitacao,
                        "prontuario": exame.prontuario,
                        "origem": exame.origem,
                        "urgente": bool(exame.urgente),
                        "descricao_itens": (
                            f"{qtd_blocos} bloco(s) · {qtd_laminas} lâmina(s)"
                            if qtd_blocos or qtd_laminas
                            else material
                        ),
                        "de_onde": "Processamento",
                        "enviado_em": fluxo.chegou_setor_em if fluxo else exame.recebido_em,
                    }
                )
            else:
                fila.append(
                    {
                        "exame_id": exame.id,
                        "numero_interno": exame.numero_interno,
                        "tipo": exame.tipo,
                        "prefixo": exame.prefixo,
                        "codigo_solicitacao": exame.codigo_solicitacao,
                        "prontuario": exame.prontuario,
                        "origem": exame.origem,
                        "especialidade": exame.especialidade,
                        "urgente": bool(exame.urgente),
                        "externo": bool(exame.externo),
                        "caminho_externo": exame.caminho_externo,
                        "material": material,
                        "qtde_blocos": qtd_blocos,
                        "qtde_laminas": qtd_laminas,
                        "laudo_situacao": laudo.situacao if laudo else None,
                        "laudo_tipo": laudo.tipo if laudo else None,
                        "patologista": laudo.patologista if laudo else None,
                        "residente": laudo.residente if laudo else None,
                        "complementos_abertos": [c.tipo for c in comps],
                        "badge_texto": fluxo.badge_texto if fluxo else None,
                        "badge_cor": fluxo.badge_cor if fluxo else None,
                        "substatus": fluxo.substatus if fluxo else None,
                        "hp_origem": (
                            origem_exame.numero_interno
                            if origem_exame
                            else (exame.referencia_hp or exame.referencia_externa)
                        ),
                        "chegou_em": fluxo.chegou_setor_em if fluxo else exame.recebido_em,
                        "responsavel_usuario": fluxo.responsavel_usuario if fluxo else None,
                    }
                )

        return {"a_receber": a_receber, "fila": fila}

    async def confirmar_chegada(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")

        fluxo = (
            await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
        ).scalar_one_or_none()
        etapa_atual = fluxo.etapa_atual if fluxo else exame.etapa_atual
        if etapa_atual not in ("AGUARDANDO_MICROSCOPIA", ETAPA_MICROSCOPIA):
            raise ValueError("Exame não está aguardando chegada na Microscopia.")

        try:
            exame.etapa_atual = ETAPA_MICROSCOPIA
            if fluxo is None:
                fluxo = FluxoExame(
                    exame_id=exame_id,
                    etapa_atual=ETAPA_MICROSCOPIA,
                    chegou_setor_em=momento,
                    recebido_setor_por=usuario,
                )
                self.session.add(fluxo)
            else:
                fluxo.etapa_atual = ETAPA_MICROSCOPIA
                fluxo.chegou_setor_em = momento
                fluxo.recebido_setor_por = usuario
                fluxo.responsavel_usuario = None

            self.session.add(
                Movimentacao(
                    exame_id=exame_id,
                    tipo=MOV_ENCAMINHAMENTO,
                    etapa_origem="PROCESSAMENTO",
                    etapa_destino=ETAPA_MICROSCOPIA,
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

        return {"exame_id": exame_id, "numero_interno": exame.numero_interno, "etapa_atual": ETAPA_MICROSCOPIA}

    async def _garantir_fluxo_microscopia(
        self, exame: Exame, usuario: str, momento: datetime, assumir: bool = True
    ) -> FluxoExame:
        fluxo = (
            await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame.id))
        ).scalar_one_or_none()
        if fluxo is None:
            fluxo = FluxoExame(
                exame_id=exame.id,
                etapa_atual=exame.etapa_atual,
                chegou_setor_em=exame.recebido_em,
                recebido_setor_por=exame.recebido_por,
                responsavel_usuario=usuario if assumir else None,
                responsavel_desde=momento if assumir else None,
            )
            self.session.add(fluxo)
            await self.session.commit()
        elif assumir and not fluxo.responsavel_usuario:
            fluxo.responsavel_usuario = usuario
            fluxo.responsavel_desde = momento
            await self.session.commit()
        return fluxo

    async def _complementos_do_exame(self, exame_id: int) -> List[Dict[str, Any]]:
        linhas = (
            await self.session.execute(
                select(PedidoComplemento, Cassete.codigo, Coloracao.sigla, Coloracao.nome)
                .outerjoin(Cassete, Cassete.id == PedidoComplemento.cassete_id)
                .outerjoin(Coloracao, Coloracao.id == PedidoComplemento.coloracao_id)
                .where(
                    PedidoComplemento.exame_id == exame_id,
                    PedidoComplemento.deleted_at.is_(None),
                )
                .order_by(PedidoComplemento.id.desc())
            )
        ).all()
        gerados_ids = [p.exame_gerado_id for p, _, _, _ in linhas if p.exame_gerado_id]
        gerados: Dict[int, Exame] = {}
        if gerados_ids:
            gerados = {
                e.id: e
                for e in (await self.session.execute(select(Exame).where(Exame.id.in_(gerados_ids)))).scalars().all()
            }
        return [
            {
                "id": p.id,
                "tipo": p.tipo,
                "etapa_destino": p.etapa_destino,
                "cassete_id": p.cassete_id,
                "cassete_codigo": cassete_codigo,
                "coloracao_id": p.coloracao_id,
                "coloracao_sigla": col_sigla,
                "coloracao_nome": col_nome,
                "instituicao_externa": p.instituicao_externa,
                "descricao": p.descricao,
                "qtde_laminas_novas": p.qtde_laminas_novas,
                "situacao": p.situacao,
                "exame_gerado_id": p.exame_gerado_id,
                "exame_gerado_numero": gerados[p.exame_gerado_id].numero_interno
                if p.exame_gerado_id in gerados
                else None,
                "arquivo_pdf_nome": p.arquivo_pdf_nome,
                "data_laudo_externo": p.data_laudo_externo,
                "material_devolvido": bool(p.material_devolvido),
                "registrado_por": p.registrado_por,
                "registrado_em": p.registrado_em,
                "concluido_por": p.concluido_por,
                "concluido_em": p.concluido_em,
            }
            for p, cassete_codigo, col_sigla, col_nome in linhas
        ]

    async def _ihqs_vinculados_ao_hp(self, hp_id: int) -> List[Dict[str, Any]]:
        ihqs = (
            await self.session.execute(
                select(Exame)
                .where(
                    Exame.exame_origem_id == hp_id,
                    Exame.tipo == "IHQ",
                    Exame.deleted_at.is_(None),
                )
                .order_by(Exame.id)
            )
        ).scalars().all()
        if not ihqs:
            return []
        ihq_ids = [i.id for i in ihqs]
        laudos_ihq = {
            l.exame_id: l
            for l in (
                await self.session.execute(
                    select(Laudo).where(Laudo.exame_id.in_(ihq_ids), Laudo.deleted_at.is_(None))
                )
            ).scalars().all()
        }
        return [
            {
                "exame_id": i.id,
                "numero_interno": i.numero_interno,
                "etapa_atual": i.etapa_atual,
                "laudo_situacao": laudos_ihq[i.id].situacao if i.id in laudos_ihq else None,
                "laudo_texto": laudos_ihq[i.id].texto if i.id in laudos_ihq else None,
            }
            for i in ihqs
        ]

    async def obter_detalhe(self, exame_id: int, usuario: str) -> Optional[Dict[str, Any]]:
        exame = (
            await self.session.execute(
                select(Exame).where(Exame.id == exame_id, Exame.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        if exame is None or exame.tipo in ("CO", "IHQ"):
            return None

        momento = datetime.now()
        fluxo = await self._garantir_fluxo_microscopia(exame, usuario, momento, assumir=True)

        proc_desc = (
            await self.session.scalar(
                select(ProcedimentoHp.descricao).where(ProcedimentoHp.id == exame.procedimento_id)
            )
            if exame.procedimento_id
            else None
        )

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

        laudos_db = (
            await self.session.execute(
                select(Laudo)
                .where(Laudo.exame_id == exame_id, Laudo.deleted_at.is_(None))
                .order_by(Laudo.id.desc())
            )
        ).scalars().all()
        laudo_atual = laudos_db[0] if laudos_db else None

        retificacoes = (
            await self.session.execute(
                select(Retificacao)
                .where(
                    Retificacao.tabela == "fluxo_exames",
                    Retificacao.registro_id == fluxo.id,
                    Retificacao.deleted_at.is_(None),
                )
                .order_by(Retificacao.id.desc())
            )
        ).scalars().all()

        return {
            "exame_id": exame.id,
            "numero_interno": exame.numero_interno,
            "tipo": exame.tipo,
            "prefixo": exame.prefixo,
            "codigo_solicitacao": exame.codigo_solicitacao,
            "prontuario": exame.prontuario,
            "origem": exame.origem,
            "especialidade": exame.especialidade,
            "unidade": exame.unidade,
            "procedimento": proc_desc,
            "urgente": bool(exame.urgente),
            "externo": bool(exame.externo),
            "caminho_externo": exame.caminho_externo,
            "etapas_realizadas_fora": exame.etapas_realizadas_fora or [],
            "referencia_externa": exame.referencia_externa,
            "numero_cmce": exame.numero_cmce,
            "etapa_atual": fluxo.etapa_atual if fluxo else exame.etapa_atual,
            "etapa_exame": exame.etapa_atual,
            "recebido_por": exame.recebido_por,
            "recebido_em": exame.recebido_em,
            "liberado_em": exame.liberado_em,
            "arquivado_em": exame.arquivado_em,
            "responsavel_edicao": fluxo.responsavel_usuario,
            "bloqueado_por_outro": bool(fluxo.responsavel_usuario and fluxo.responsavel_usuario != usuario),
            "macroscopia": {
                "fluxo_id": fluxo.id,
                "mascara_utilizada": fluxo.mascara_utilizada,
                "descricao_macroscopica": fluxo.descricao_macroscopica,
                "retificacoes": [
                    {
                        "id": r.id,
                        "justificativa": r.justificativa,
                        "registrado_por": r.registrado_por,
                        "registrado_em": r.registrado_em,
                    }
                    for r in retificacoes
                ],
            },
            "amostras": [
                {
                    "id": a.id,
                    "numero_amostra": a.numero_amostra,
                    "sigla_exame": a.sigla_exame,
                    "nome_exame": a.nome_exame,
                    "descricao": a.descricao_informada or a.descricao_material,
                }
                for a in amostras
            ],
            "cassetes": [
                {
                    "id": c.id,
                    "codigo": c.codigo,
                    "amostra_numero": c.amostra_numero,
                    "topografia": c.amostra_topografia,
                    "fragmentos": c.fragmentos,
                    "processamento": c.processamento,
                }
                for c in cassetes
            ],
            "laminas": [
                {
                    "id": l.id,
                    "codigo": l.codigo,
                    "cassete_id": l.cassete_id,
                    "cassete_codigo": l.cassete_codigo,
                    "coloracao": l.coloracao,
                    "origem": l.origem,
                    "situacao": l.situacao,
                }
                for l in laminas
            ],
            "laudo": self._laudo_para_dict(laudo_atual) if laudo_atual else None,
            "complementos": await self._complementos_do_exame(exame_id),
            "ihqs_vinculados": await self._ihqs_vinculados_ao_hp(exame_id) if exame.tipo == "HP" else [],
            "coloracoes_especiais": await self.listar_coloracoes(somente_especiais=True),
        }

    def _laudo_para_dict(self, laudo: Laudo) -> Dict[str, Any]:
        return {
            "id": laudo.id,
            "exame_id": laudo.exame_id,
            "tipo": laudo.tipo,
            "situacao": laudo.situacao,
            "desfecho": laudo.desfecho,
            "microscopia_texto": laudo.microscopia_texto,
            "texto": laudo.texto,
            "comentario_residente": laudo.comentario_residente,
            "liberar_com_hp": bool(laudo.liberar_com_hp),
            "residente": laudo.residente,
            "patologista": laudo.patologista,
            "digitado_em": laudo.digitado_em,
            "pre_laudo_em": laudo.pre_laudo_em,
            "aprovado_em": laudo.aprovado_em,
            "laudo_copiado_aghu": bool(laudo.laudo_copiado_aghu),
            "laudo_copiado_por": laudo.laudo_copiado_por,
            "laudo_copiado_em": laudo.laudo_copiado_em,
            "registrado_por": laudo.registrado_por,
            "registrado_em": laudo.registrado_em,
        }

    async def alterar_reserva_edicao(
        self, exame_id: int, usuario: str, assumir: bool, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")
        fluxo = await self._garantir_fluxo_microscopia(exame, usuario, momento, assumir=False)
        if assumir:
            fluxo.responsavel_usuario = usuario
            fluxo.responsavel_desde = momento
        else:
            if fluxo.responsavel_usuario == usuario:
                fluxo.responsavel_usuario = None
                fluxo.responsavel_desde = None
        await self.session.commit()
        return {
            "exame_id": exame_id,
            "responsavel_edicao": fluxo.responsavel_usuario,
            "bloqueado_por_outro": bool(fluxo.responsavel_usuario and fluxo.responsavel_usuario != usuario),
        }

    async def _exigir_nao_bloqueado(self, exame_id: int, usuario: str) -> FluxoExame:
        fluxo = (
            await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
        ).scalar_one_or_none()
        if fluxo and fluxo.responsavel_usuario and fluxo.responsavel_usuario != usuario:
            raise PermissionError(f"Caso em edição por {fluxo.responsavel_usuario}.")
        if fluxo is None:
            exame = await self.session.get(Exame, exame_id)
            if exame is None:
                raise LookupError("Exame não encontrado.")
            fluxo = FluxoExame(
                exame_id=exame_id,
                etapa_atual=exame.etapa_atual,
                chegou_setor_em=exame.recebido_em,
                recebido_setor_por=exame.recebido_por,
                responsavel_usuario=usuario,
            )
            self.session.add(fluxo)
            await self.session.flush()
        return fluxo

    async def _obter_ou_criar_laudo(self, exame_id: int, usuario: str, momento: datetime) -> Laudo:
        laudo = (
            await self.session.execute(
                select(Laudo)
                .where(Laudo.exame_id == exame_id, Laudo.deleted_at.is_(None))
                .order_by(Laudo.id.desc())
            )
        ).scalars().first()
        if laudo is None:
            laudo = Laudo(
                exame_id=exame_id,
                tipo=TIPO_LAUDO_DEFINITIVO,
                situacao=SITUACAO_LAUDO_EM_ELABORACAO,
                registrado_por=usuario,
                registrado_em=momento,
            )
            self.session.add(laudo)
            await self.session.flush()
        return laudo

    async def salvar_laudo(
        self, exame_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")
        if exame.etapa_atual in (ETAPA_ARQUIVO, ETAPA_CANCELADO, ETAPA_ESTORNADO):
            raise ValueError("Este exame já foi encerrado e não pode ter o laudo alterado.")

        await self._exigir_nao_bloqueado(exame_id, usuario)
        try:
            laudo = await self._obter_ou_criar_laudo(exame_id, usuario, momento)
            if laudo.situacao == SITUACAO_LAUDO_APROVADO:
                raise ValueError("O laudo já foi aprovado e não pode ser alterado.")

            texto_anterior = laudo.texto
            if "tipo" in dados and dados["tipo"] is not None:
                laudo.tipo = dados["tipo"]
            if "desfecho" in dados:
                laudo.desfecho = dados["desfecho"]
            if "microscopia_texto" in dados:
                laudo.microscopia_texto = dados["microscopia_texto"]
            if "comentario_residente" in dados:
                laudo.comentario_residente = dados["comentario_residente"]
            if "liberar_com_hp" in dados and dados["liberar_com_hp"] is not None:
                laudo.liberar_com_hp = bool(dados["liberar_com_hp"])
            if "texto" in dados:
                laudo.texto = dados["texto"]
                if laudo.texto and not laudo.digitado_em:
                    laudo.digitado_em = momento
                if laudo.texto != texto_anterior and laudo.laudo_copiado_aghu:
                    laudo.laudo_copiado_aghu = False
                    laudo.laudo_copiado_por = None
                    laudo.laudo_copiado_em = None
            if "residente" in dados:
                laudo.residente = dados["residente"]
            if "patologista" in dados:
                laudo.patologista = dados["patologista"]
            if "situacao" in dados and dados["situacao"] is not None:
                laudo.situacao = dados["situacao"]
                if dados["situacao"] == SITUACAO_LAUDO_PRE_LAUDO and not laudo.pre_laudo_em:
                    laudo.pre_laudo_em = momento

            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return self._laudo_para_dict(laudo)

    async def aprovar_laudo(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")
        if exame.etapa_atual in (ETAPA_ARQUIVO, ETAPA_CANCELADO, ETAPA_ESTORNADO):
            raise ValueError("Este exame já foi encerrado.")

        await self._exigir_nao_bloqueado(exame_id, usuario)
        laudo = (
            await self.session.execute(
                select(Laudo)
                .where(Laudo.exame_id == exame_id, Laudo.deleted_at.is_(None))
                .order_by(Laudo.id.desc())
            )
        ).scalars().first()
        if laudo is None or not (laudo.texto or "").strip():
            raise ValueError("Escreva o texto do laudo antes de aprovar.")
        if laudo.situacao == SITUACAO_LAUDO_APROVADO:
            raise ValueError("O laudo já foi aprovado.")

        try:
            if not laudo.patologista:
                laudo.patologista = usuario
            if not laudo.desfecho:
                laudo.desfecho = "DIAGNOSTICO"
            laudo.situacao = SITUACAO_LAUDO_APROVADO
            laudo.aprovado_em = momento
            if not laudo.digitado_em:
                laudo.digitado_em = momento
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return self._laudo_para_dict(laudo)

    async def marcar_laudo_aghu(
        self, exame_id: int, registrado: bool, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")
        if exame.etapa_atual in (ETAPA_ARQUIVO, ETAPA_CANCELADO, ETAPA_ESTORNADO):
            raise ValueError("Este exame já foi encerrado.")

        laudo = (
            await self.session.execute(
                select(Laudo)
                .where(Laudo.exame_id == exame_id, Laudo.deleted_at.is_(None))
                .order_by(Laudo.id.desc())
            )
        ).scalars().first()
        if laudo is None or not (laudo.texto or "").strip():
            raise ValueError("Escreva o laudo antes de marcar que ele foi registrado no AGHU.")

        try:
            if registrado:
                laudo.laudo_copiado_aghu = True
                laudo.laudo_copiado_por = usuario
                laudo.laudo_copiado_em = momento
            else:
                laudo.laudo_copiado_aghu = False
                laudo.laudo_copiado_por = None
                laudo.laudo_copiado_em = None
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return self._laudo_para_dict(laudo)

    async def concluir_exame(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")
        if exame.etapa_atual == ETAPA_ARQUIVO:
            raise ValueError("Exame já concluído e encaminhado ao Arquivo.")

        laudo = (
            await self.session.execute(
                select(Laudo)
                .where(Laudo.exame_id == exame_id, Laudo.deleted_at.is_(None))
                .order_by(Laudo.id.desc())
            )
        ).scalars().first()
        if laudo is None or laudo.situacao != SITUACAO_LAUDO_APROVADO:
            raise ValueError("O laudo precisa estar aprovado pelo patologista para concluir o exame.")

        try:
            exame.etapa_atual = ETAPA_ARQUIVO
            exame.arquivado_em = momento
            if laudo.laudo_copiado_aghu and not exame.liberado_em:
                exame.liberado_em = momento

            fluxo = (
                await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
            ).scalar_one_or_none()
            if fluxo is None:
                fluxo = FluxoExame(
                    exame_id=exame_id,
                    etapa_atual=ETAPA_ARQUIVO,
                    chegou_setor_em=momento,
                    recebido_setor_por=usuario,
                )
                self.session.add(fluxo)
            else:
                fluxo.etapa_atual = ETAPA_ARQUIVO
                fluxo.chegou_setor_em = momento
                fluxo.recebido_setor_por = usuario
                fluxo.responsavel_usuario = None
                fluxo.badge_texto = None
                fluxo.badge_cor = None
                fluxo.substatus = None

            self.session.add(
                Movimentacao(
                    exame_id=exame_id,
                    tipo=MOV_ENCAMINHAMENTO,
                    etapa_origem=ETAPA_MICROSCOPIA,
                    etapa_destino=ETAPA_ARQUIVO,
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
        return {"exame_id": exame_id, "numero_interno": exame.numero_interno, "etapa_atual": ETAPA_ARQUIVO}

    async def corrigir_macroscopia(
        self, exame_id: int, nova_descricao: str, justificativa: str, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")
        fluxo = await self._exigir_nao_bloqueado(exame_id, usuario)
        descricao_anterior = fluxo.descricao_macroscopica or ""
        try:
            fluxo.descricao_macroscopica = nova_descricao
            ret = Retificacao(
                tabela="fluxo_exames",
                registro_id=fluxo.id,
                justificativa=justificativa,
                registrado_por=usuario,
                registrado_em=momento,
            )
            self.session.add(ret)
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return {
            "fluxo_id": fluxo.id,
            "descricao_anterior": descricao_anterior,
            "descricao_nova": fluxo.descricao_macroscopica,
            "retificacao_id": ret.id,
        }

    async def retornar_setor(
        self, exame_id: int, tipo_retorno: str, motivo: str, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")
        if tipo_retorno == MOV_RETORNO_CORRECAO and exame.tipo != "HP":
            raise ValueError("Retorno para correção na Macroscopia é permitido apenas para exames HP/HD.")

        fluxo = await self._exigir_nao_bloqueado(exame_id, usuario)
        try:
            if tipo_retorno == MOV_RETORNO_CORRECAO:
                exame.etapa_atual = ETAPA_RECEPCAO
                fluxo.etapa_atual = ETAPA_MACROSCOPIA
                fluxo.responsavel_usuario = None
                fluxo.chegou_setor_em = momento
                fluxo.badge_texto = "Correção da macro"
                fluxo.badge_cor = "blue"
                fluxo.substatus = f"Devolvido da Microscopia: {motivo[:60]}"
                etapa_destino = ETAPA_MACROSCOPIA
            elif tipo_retorno == MOV_RETORNO_ERRO:
                exame.etapa_atual = ETAPA_RECEPCAO
                fluxo.etapa_atual = ETAPA_RECEPCAO
                fluxo.responsavel_usuario = None
                fluxo.chegou_setor_em = momento
                fluxo.badge_texto = "Bloqueado (erro)"
                fluxo.badge_cor = "red"
                fluxo.substatus = f"Retorno por erro: {motivo[:60]}"
                etapa_destino = ETAPA_RECEPCAO
            else:
                raise ValueError("Tipo de retorno inválido.")

            self.session.add(
                Movimentacao(
                    exame_id=exame_id,
                    tipo=tipo_retorno,
                    etapa_origem=ETAPA_MICROSCOPIA,
                    etapa_destino=etapa_destino,
                    etapa_retorno=ETAPA_MICROSCOPIA if tipo_retorno == MOV_RETORNO_CORRECAO else None,
                    motivo=motivo,
                    registrado_por=usuario,
                    registrado_em=momento,
                )
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return {
            "exame_id": exame_id,
            "numero_interno": exame.numero_interno,
            "tipo_retorno": tipo_retorno,
            "etapa_destino": etapa_destino,
        }

    async def solicitar_complemento(
        self, exame_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None:
            raise LookupError("Exame não encontrado.")
        tipo = dados["tipo"]
        if tipo == COMPLEMENTO_REVISAO_PECA and exame.tipo != "HP":
            raise ValueError("Revisão da peça é permitida apenas para exames HP/HD.")

        cassete_id = dados.get("cassete_id")
        if cassete_id is not None:
            cassete = await self.session.get(Cassete, cassete_id)
            if cassete is None or cassete.exame_id != exame_id:
                raise ValueError("Cassete informado não pertence a este exame.")

        coloracao_id = dados.get("coloracao_id")
        if coloracao_id is not None:
            cor = await self.session.get(Coloracao, coloracao_id)
            if cor is None or cor.deleted_at is not None:
                raise ValueError("Coloração especial inválida.")

        etapa_destino = {
            COMPLEMENTO_NOVO_RECORTE: "PROCESSAMENTO",
            COMPLEMENTO_COLORACAO_ESPECIAL: "PROCESSAMENTO",
            COMPLEMENTO_REVISAO_PECA: "MACROSCOPIA",
            COMPLEMENTO_IHQ: "IHQ",
            COMPLEMENTO_REDE_TERCEIRIZADA: None,
        }[tipo]

        fluxo = await self._exigir_nao_bloqueado(exame_id, usuario)
        try:
            pedido = PedidoComplemento(
                exame_id=exame_id,
                tipo=tipo,
                etapa_destino=etapa_destino,
                cassete_id=cassete_id,
                coloracao_id=coloracao_id,
                instituicao_externa=(dados.get("instituicao_externa") or "").strip() or None,
                descricao=(dados.get("descricao") or "").strip() or None,
                situacao=SITUACAO_COMPLEMENTO_ABERTO,
                registrado_por=usuario,
                registrado_em=momento,
            )
            self.session.add(pedido)
            await self.session.flush()

            if tipo in (COMPLEMENTO_NOVO_RECORTE, COMPLEMENTO_COLORACAO_ESPECIAL):
                exame.etapa_atual = ETAPA_RECEPCAO
                fluxo.etapa_atual = "AGUARDANDO_PROCESSAMENTO"
                fluxo.responsavel_usuario = None
                fluxo.chegou_setor_em = momento
                fluxo.badge_texto = "Recorte do bloco" if tipo == COMPLEMENTO_NOVO_RECORTE else "Coloração especial"
                fluxo.badge_cor = "blue"
                fluxo.substatus = f"Pedido da Microscopia ({usuario})"
                self.session.add(
                    Movimentacao(
                        exame_id=exame_id,
                        tipo=MOV_ENCAMINHAMENTO,
                        etapa_origem=ETAPA_MICROSCOPIA,
                        etapa_destino="PROCESSAMENTO",
                        etapa_retorno=ETAPA_MICROSCOPIA,
                        motivo=pedido.descricao,
                        registrado_por=usuario,
                        registrado_em=momento,
                    )
                )
            elif tipo == COMPLEMENTO_REVISAO_PECA:
                exame.etapa_atual = ETAPA_RECEPCAO
                fluxo.etapa_atual = ETAPA_MACROSCOPIA
                fluxo.responsavel_usuario = None
                fluxo.chegou_setor_em = momento
                fluxo.badge_texto = "Revisão da peça"
                fluxo.badge_cor = "blue"
                fluxo.substatus = f"Pedido da Microscopia ({usuario})"
                self.session.add(
                    Movimentacao(
                        exame_id=exame_id,
                        tipo=MOV_ENCAMINHAMENTO,
                        etapa_origem=ETAPA_MICROSCOPIA,
                        etapa_destino=ETAPA_MACROSCOPIA,
                        etapa_retorno=ETAPA_MICROSCOPIA,
                        motivo=pedido.descricao,
                        registrado_por=usuario,
                        registrado_em=momento,
                    )
                )

            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        complementos = await self._complementos_do_exame(exame_id)
        return next(c for c in complementos if c["id"] == pedido.id)

    async def concluir_complemento(
        self, pedido_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        pedido = await self.session.get(PedidoComplemento, pedido_id)
        if pedido is None or pedido.deleted_at is not None:
            raise LookupError("Pedido de complemento não encontrado.")
        if pedido.situacao != SITUACAO_COMPLEMENTO_ABERTO:
            raise ValueError("Este pedido de complemento já foi encerrado.")

        qtde_novas = dados.get("qtde_laminas_novas")
        try:
            pedido.situacao = SITUACAO_COMPLEMENTO_CONCLUIDO
            pedido.qtde_laminas_novas = qtde_novas
            pedido.concluido_por = usuario
            pedido.concluido_em = momento

            if (
                pedido.tipo in (COMPLEMENTO_NOVO_RECORTE, COMPLEMENTO_COLORACAO_ESPECIAL)
                and qtde_novas
                and qtde_novas > 0
                and pedido.cassete_id
            ):
                cassete = await self.session.get(Cassete, pedido.cassete_id)
                if cassete is not None:
                    cor_nome = "HE (Recorte)"
                    if pedido.coloracao_id:
                        cor = await self.session.get(Coloracao, pedido.coloracao_id)
                        if cor:
                            cor_nome = cor.sigla
                    existentes = await self.session.scalar(
                        select(func.count()).where(Lamina.cassete_id == cassete.id)
                    )
                    for idx in range(qtde_novas):
                        codigo_lamina = f"{cassete.codigo}{(existentes or 0) + idx + 1}"
                        self.session.add(
                            Lamina(
                                exame_id=pedido.exame_id,
                                cassete_id=cassete.id,
                                cassete_codigo=cassete.codigo,
                                codigo=codigo_lamina,
                                coloracao=cor_nome,
                                origem=f"Complemento · {pedido.tipo}",
                                situacao="Montada",
                            )
                        )

            # Se o exame estava em setor auxiliar por causa do complemento, devolve à Microscopia
            exame = await self.session.get(Exame, pedido.exame_id)
            fluxo = (
                await self.session.execute(
                    select(FluxoExame).where(FluxoExame.exame_id == pedido.exame_id)
                )
            ).scalar_one_or_none()
            if (
                exame is not None
                and fluxo is not None
                and fluxo.etapa_atual in ("AGUARDANDO_PROCESSAMENTO", "PROCESSAMENTO", "MACROSCOPIA")
            ):
                exame.etapa_atual = ETAPA_MICROSCOPIA
                fluxo.etapa_atual = ETAPA_MICROSCOPIA
                fluxo.responsavel_usuario = None
                fluxo.chegou_setor_em = momento
                fluxo.badge_texto = "Complemento pronto"
                fluxo.badge_cor = "green"
                fluxo.substatus = None
                self.session.add(
                    Movimentacao(
                        exame_id=pedido.exame_id,
                        tipo=MOV_ENCAMINHAMENTO,
                        etapa_origem=pedido.etapa_destino or "PROCESSAMENTO",
                        etapa_destino=ETAPA_MICROSCOPIA,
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

        complementos = await self._complementos_do_exame(pedido.exame_id)
        return next(c for c in complementos if c["id"] == pedido.id)

    async def cancelar_complemento(self, pedido_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        pedido = await self.session.get(PedidoComplemento, pedido_id)
        if pedido is None or pedido.deleted_at is not None:
            raise LookupError("Pedido de complemento não encontrado.")
        if pedido.situacao != SITUACAO_COMPLEMENTO_ABERTO:
            raise ValueError("Apenas pedidos em aberto podem ser cancelados.")
        try:
            pedido.situacao = SITUACAO_COMPLEMENTO_CANCELADO
            pedido.concluido_por = usuario
            pedido.concluido_em = momento
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        complementos = await self._complementos_do_exame(pedido.exame_id)
        return next(c for c in complementos if c["id"] == pedido.id)

    async def obter_complemento(self, pedido_id: int) -> Optional[Dict[str, Any]]:
        pedido = await self.session.get(PedidoComplemento, pedido_id)
        if pedido is None or pedido.deleted_at is not None:
            return None
        return {
            "id": pedido.id,
            "exame_id": pedido.exame_id,
            "tipo": pedido.tipo,
            "situacao": pedido.situacao,
            "arquivo_pdf_nome": pedido.arquivo_pdf_nome,
            "arquivo_pdf_caminho": pedido.arquivo_pdf_caminho,
        }

    async def registrar_retorno_rede(
        self, pedido_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        pedido = await self.session.get(PedidoComplemento, pedido_id)
        if pedido is None or pedido.deleted_at is not None:
            raise LookupError("Pedido de rede terceirizada não encontrado.")
        if pedido.tipo != COMPLEMENTO_REDE_TERCEIRIZADA:
            raise ValueError("Este pedido não é de rede terceirizada.")

        try:
            pedido.data_laudo_externo = dados.get("data_laudo_externo")
            pedido.material_devolvido = bool(dados.get("material_devolvido"))
            if dados.get("arquivo_pdf_nome"):
                pedido.arquivo_pdf_nome = dados["arquivo_pdf_nome"]
            if dados.get("arquivo_pdf_caminho"):
                pedido.arquivo_pdf_caminho = dados["arquivo_pdf_caminho"]
            pedido.situacao = SITUACAO_COMPLEMENTO_CONCLUIDO
            pedido.concluido_por = usuario
            pedido.concluido_em = momento
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        complementos = await self._complementos_do_exame(pedido.exame_id)
        return next(c for c in complementos if c["id"] == pedido.id)

    # ------------------------------------------------------------------
    # Laudo de IHQ (Tela 22 / UC018)
    # ------------------------------------------------------------------

    async def obter_detalhe_laudo_ihq(self, exame_id: int, usuario: str) -> Optional[Dict[str, Any]]:
        exame = (
            await self.session.execute(
                select(Exame).where(Exame.id == exame_id, Exame.tipo == "IHQ", Exame.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        if exame is None:
            return None

        momento = datetime.now()
        fluxo = await self._garantir_fluxo_microscopia(exame, usuario, momento, assumir=True)

        origem = await self.session.get(Exame, exame.exame_origem_id) if exame.exame_origem_id else None
        origem_fluxo = (
            (
                await self.session.execute(
                    select(FluxoExame).where(FluxoExame.exame_id == origem.id)
                )
            ).scalar_one_or_none()
            if origem
            else None
        )

        cassetes_hp: Dict[int, Cassete] = {}
        if origem is not None:
            cassetes_hp = {
                c.id: c
                for c in (
                    await self.session.execute(select(Cassete).where(Cassete.exame_id == origem.id))
                ).scalars().all()
            }

        anticorpos_catalogo = (
            await self.session.execute(
                select(Anticorpo).where(Anticorpo.ativo.is_(True), Anticorpo.deleted_at.is_(None)).order_by(Anticorpo.nome)
            )
        ).scalars().all()
        anticorpos_nomes = {a.id: a.nome for a in anticorpos_catalogo}
        if not anticorpos_nomes:
            anticorpos_nomes = {
                a.id: a.nome
                for a in (await self.session.execute(select(Anticorpo))).scalars().all()
            }

        rodadas_db = (
            await self.session.execute(
                select(RodadaIhq)
                .where(RodadaIhq.exame_id == exame_id, RodadaIhq.deleted_at.is_(None))
                .order_by(RodadaIhq.numero.desc())
            )
        ).scalars().all()

        rodadas: List[Dict[str, Any]] = []
        for r in rodadas_db:
            blocos = (
                await self.session.execute(
                    select(RodadaIhqBloco).where(
                        RodadaIhqBloco.rodada_id == r.id, RodadaIhqBloco.deleted_at.is_(None)
                    )
                )
            ).scalars().all()
            ants = (
                await self.session.execute(
                    select(RodadaIhqAnticorpo)
                    .where(
                        RodadaIhqAnticorpo.rodada_id == r.id,
                        RodadaIhqAnticorpo.deleted_at.is_(None),
                    )
                    .order_by(RodadaIhqAnticorpo.id)
                )
            ).scalars().all()
            rodadas.append(
                {
                    "id": r.id,
                    "numero": r.numero,
                    "situacao": r.situacao,
                    "tecnico_id": r.tecnico_id,
                    "qtde_laminas": r.qtde_laminas,
                    "concluida_em": r.concluida_em,
                    "blocos": [
                        {
                            "id": b.id,
                            "cassete_id": b.cassete_id,
                            "codigo": cassetes_hp[b.cassete_id].codigo if b.cassete_id in cassetes_hp else None,
                            "identificacao": b.identificacao,
                        }
                        for b in blocos
                    ],
                    "anticorpos": [
                        {
                            "id": a.id,
                            "anticorpo_id": a.anticorpo_id,
                            "nome": anticorpos_nomes.get(a.anticorpo_id, f"#{a.anticorpo_id}"),
                            "resultado": a.resultado,
                            "percentual_celulas": a.percentual_celulas,
                            "intensidade": a.intensidade,
                            "padrao": a.padrao,
                        }
                        for a in ants
                    ],
                }
            )

        laudo = (
            await self.session.execute(
                select(Laudo)
                .where(Laudo.exame_id == exame_id, Laudo.deleted_at.is_(None))
                .order_by(Laudo.id.desc())
            )
        ).scalars().first()

        origem_laudo = (
            (
                await self.session.execute(
                    select(Laudo)
                    .where(Laudo.exame_id == origem.id, Laudo.deleted_at.is_(None))
                    .order_by(Laudo.id.desc())
                )
            ).scalars().first()
            if origem
            else None
        )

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
            "referencia_hp": exame.referencia_hp,
            "referencia_externa": exame.referencia_externa,
            "etapa_atual": fluxo.etapa_atual if fluxo else exame.etapa_atual,
            "etapa_exame": exame.etapa_atual,
            "recebido_por": exame.recebido_por,
            "recebido_em": exame.recebido_em,
            "liberado_em": exame.liberado_em,
            "arquivado_em": exame.arquivado_em,
            "responsavel_edicao": fluxo.responsavel_usuario,
            "bloqueado_por_outro": bool(fluxo.responsavel_usuario and fluxo.responsavel_usuario != usuario),
            "exame_origem": (
                {
                    "exame_id": origem.id,
                    "numero_interno": origem.numero_interno,
                    "etapa_atual": origem.etapa_atual,
                    "liberado_em": origem.liberado_em,
                    "laudo_situacao": origem_laudo.situacao if origem_laudo else None,
                    "descricao_macroscopica": origem_fluxo.descricao_macroscopica if origem_fluxo else None,
                }
                if origem
                else None
            ),
            "catalogo_anticorpos": [
                {"id": c.id, "nome": c.nome} for c in anticorpos_catalogo
            ],
            "rodadas": rodadas,
            "laudo": self._laudo_para_dict(laudo) if laudo else None,
        }

    async def salvar_laudo_ihq(
        self, exame_id: int, dados: Dict[str, Any], usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None or exame.tipo != "IHQ":
            raise LookupError("Exame IHQ não encontrado.")
        if exame.etapa_atual in (ETAPA_ARQUIVO, ETAPA_CANCELADO, ETAPA_ESTORNADO):
            raise ValueError("Exame IHQ já encerrado.")

        await self._exigir_nao_bloqueado(exame_id, usuario)
        try:
            # Atualiza resultados dos anticorpos se enviados
            for item in dados.get("resultados_anticorpos", []):
                reg = await self.session.get(RodadaIhqAnticorpo, item["id"])
                if reg is None or reg.deleted_at is not None:
                    raise ValueError(f"Registro de anticorpo {item['id']} não encontrado.")
                rodada = await self.session.get(RodadaIhq, reg.rodada_id)
                if rodada is None or rodada.exame_id != exame_id:
                    raise ValueError("Anticorpo não pertence a este exame IHQ.")
                reg.resultado = (item.get("resultado") or "").strip() or None
                if "percentual_celulas" in item:
                    reg.percentual_celulas = (item.get("percentual_celulas") or "").strip() or None
                if "intensidade" in item:
                    reg.intensidade = (item.get("intensidade") or "").strip() or None
                if "padrao" in item:
                    reg.padrao = (item.get("padrao") or "").strip() or None

            laudo = await self._obter_ou_criar_laudo(exame_id, usuario, momento)
            if laudo.situacao == SITUACAO_LAUDO_APROVADO:
                raise ValueError("O laudo do IHQ já foi aprovado e não pode ser alterado.")

            texto_anterior = laudo.texto
            if "tipo" in dados and dados["tipo"] is not None:
                laudo.tipo = dados["tipo"]
            if "desfecho" in dados:
                laudo.desfecho = dados["desfecho"]
            if "comentario_residente" in dados:
                laudo.comentario_residente = dados["comentario_residente"]
            if "liberar_com_hp" in dados and dados["liberar_com_hp"] is not None:
                laudo.liberar_com_hp = bool(dados["liberar_com_hp"])
            if "texto" in dados:
                laudo.texto = dados["texto"]
                if laudo.texto and not laudo.digitado_em:
                    laudo.digitado_em = momento
                if laudo.texto != texto_anterior and laudo.laudo_copiado_aghu:
                    laudo.laudo_copiado_aghu = False
                    laudo.laudo_copiado_por = None
                    laudo.laudo_copiado_em = None
            if "residente" in dados:
                laudo.residente = dados["residente"]
            if "patologista" in dados:
                laudo.patologista = dados["patologista"]
            if "situacao" in dados and dados["situacao"] is not None:
                laudo.situacao = dados["situacao"]
                if dados["situacao"] == SITUACAO_LAUDO_PRE_LAUDO and not laudo.pre_laudo_em:
                    laudo.pre_laudo_em = momento

            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        return (await self.obter_detalhe_laudo_ihq(exame_id, usuario))  # type: ignore[return-value]

    async def aprovar_laudo_ihq(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        return await self.aprovar_laudo(exame_id, usuario, momento)

    async def concluir_laudo_ihq(self, exame_id: int, usuario: str, momento: datetime) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None or exame.tipo != "IHQ":
            raise LookupError("Exame IHQ não encontrado.")
        if exame.etapa_atual == ETAPA_ARQUIVO:
            raise ValueError("Exame IHQ já concluído.")

        laudo = (
            await self.session.execute(
                select(Laudo)
                .where(Laudo.exame_id == exame_id, Laudo.deleted_at.is_(None))
                .order_by(Laudo.id.desc())
            )
        ).scalars().first()
        if laudo is None or laudo.situacao != SITUACAO_LAUDO_APROVADO:
            raise ValueError("Aprove o laudo próprio do IHQ antes de concluir.")

        hp_retornado_id: Optional[int] = None
        try:
            exame.etapa_atual = ETAPA_ARQUIVO
            exame.arquivado_em = momento
            if laudo.laudo_copiado_aghu and not exame.liberado_em:
                exame.liberado_em = momento

            fluxo = (
                await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
            ).scalar_one_or_none()
            if fluxo is None:
                self.session.add(
                    FluxoExame(
                        exame_id=exame_id,
                        etapa_atual=ETAPA_ARQUIVO,
                        chegou_setor_em=momento,
                        recebido_setor_por=usuario,
                    )
                )
            else:
                fluxo.etapa_atual = ETAPA_ARQUIVO
                fluxo.chegou_setor_em = momento
                fluxo.recebido_setor_por = usuario
                fluxo.responsavel_usuario = None
                fluxo.badge_texto = None
                fluxo.badge_cor = None

            self.session.add(
                Movimentacao(
                    exame_id=exame_id,
                    tipo=MOV_ENCAMINHAMENTO,
                    etapa_origem=ETAPA_MICROSCOPIA,
                    etapa_destino=ETAPA_ARQUIVO,
                    registrado_por=usuario,
                    registrado_em=momento,
                    recebido_por=usuario,
                    recebido_em=momento,
                )
            )

            # UC018: fecha eventual pedido de IHQ em aberto no HP de origem e devolve o HP à fila da Microscopia
            if exame.exame_origem_id:
                hp = await self.session.get(Exame, exame.exame_origem_id)
                if hp is not None and hp.deleted_at is None:
                    pedidos_abertos = (
                        await self.session.execute(
                            select(PedidoComplemento).where(
                                PedidoComplemento.exame_id == hp.id,
                                PedidoComplemento.tipo == COMPLEMENTO_IHQ,
                                PedidoComplemento.situacao == SITUACAO_COMPLEMENTO_ABERTO,
                                PedidoComplemento.deleted_at.is_(None),
                            )
                        )
                    ).scalars().all()
                    for p in pedidos_abertos:
                        p.situacao = SITUACAO_COMPLEMENTO_CONCLUIDO
                        p.exame_gerado_id = exame.id
                        p.concluido_por = usuario
                        p.concluido_em = momento

                    if hp.etapa_atual not in (ETAPA_CANCELADO, ETAPA_ESTORNADO, ETAPA_ARQUIVO):
                        hp.etapa_atual = ETAPA_MICROSCOPIA
                        hp_fluxo = (
                            await self.session.execute(
                                select(FluxoExame).where(FluxoExame.exame_id == hp.id)
                            )
                        ).scalar_one_or_none()
                        if hp_fluxo is None:
                            self.session.add(
                                FluxoExame(
                                    exame_id=hp.id,
                                    etapa_atual=ETAPA_MICROSCOPIA,
                                    chegou_setor_em=momento,
                                    recebido_setor_por=usuario,
                                    badge_texto="Retorno IHQ",
                                    badge_cor="green",
                                    substatus=f"Laudo {exame.numero_interno} liberado",
                                )
                            )
                        else:
                            hp_fluxo.etapa_atual = ETAPA_MICROSCOPIA
                            hp_fluxo.chegou_setor_em = momento
                            hp_fluxo.responsavel_usuario = None
                            hp_fluxo.badge_texto = "Retorno IHQ"
                            hp_fluxo.badge_cor = "green"
                            hp_fluxo.substatus = f"Laudo {exame.numero_interno} liberado"
                        hp_retornado_id = hp.id

            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        return {
            "exame_id": exame_id,
            "numero_interno": exame.numero_interno,
            "etapa_atual": ETAPA_ARQUIVO,
            "hp_retornado_id": hp_retornado_id,
        }

    async def solicitar_nova_rodada_ihq(
        self, exame_id: int, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None or exame.tipo != "IHQ":
            raise LookupError("Exame IHQ não encontrado.")
        if exame.etapa_atual in (ETAPA_ARQUIVO, ETAPA_CANCELADO, ETAPA_ESTORNADO):
            raise ValueError("Não é possível abrir nova rodada em exame encerrado.")

        ultimo_num = await self.session.scalar(
            select(func.max(RodadaIhq.numero)).where(
                RodadaIhq.exame_id == exame_id, RodadaIhq.deleted_at.is_(None)
            )
        )
        proximo_num = (ultimo_num or 0) + 1
        try:
            nova_rodada = RodadaIhq(
                exame_id=exame_id,
                numero=proximo_num,
                situacao=IHQ_A_FAZER,
                registrado_por=usuario,
                registrado_em=momento,
            )
            self.session.add(nova_rodada)
            exame.etapa_atual = ETAPA_IHQ

            fluxo = (
                await self.session.execute(select(FluxoExame).where(FluxoExame.exame_id == exame_id))
            ).scalar_one_or_none()
            if fluxo is None:
                self.session.add(
                    FluxoExame(
                        exame_id=exame_id,
                        etapa_atual=ETAPA_IHQ,
                        chegou_setor_em=momento,
                        recebido_setor_por=usuario,
                        badge_texto="Nova rodada",
                        badge_cor="blue",
                    )
                )
            else:
                fluxo.etapa_atual = ETAPA_IHQ
                fluxo.chegou_setor_em = momento
                fluxo.responsavel_usuario = None
                fluxo.badge_texto = "Nova rodada"
                fluxo.badge_cor = "blue"

            self.session.add(
                Movimentacao(
                    exame_id=exame_id,
                    tipo=MOV_ENCAMINHAMENTO,
                    etapa_origem=ETAPA_MICROSCOPIA,
                    etapa_destino=ETAPA_IHQ,
                    registrado_por=usuario,
                    registrado_em=momento,
                    observacao=f"Solicitada {proximo_num}ª rodada de IHQ.",
                )
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        return {
            "exame_id": exame_id,
            "numero_interno": exame.numero_interno,
            "rodada_numero": proximo_num,
            "etapa_atual": ETAPA_IHQ,
        }

    async def adicionar_anticorpo_ihq(
        self, exame_id: int, anticorpo_id: int, usuario: str, momento: datetime
    ) -> Dict[str, Any]:
        """Adiciona um anticorpo à rodada mais recente de um exame IHQ na Microscopia."""
        exame = await self.session.get(Exame, exame_id)
        if exame is None or exame.deleted_at is not None or exame.tipo != "IHQ":
            raise LookupError("Exame IHQ não encontrado.")
        if exame.etapa_atual in (ETAPA_ARQUIVO, ETAPA_CANCELADO, ETAPA_ESTORNADO):
            raise ValueError("Exame IHQ já encerrado.")

        await self._exigir_nao_bloqueado(exame_id, usuario)
        anticorpo = await self.session.get(Anticorpo, anticorpo_id)
        if anticorpo is None or anticorpo.deleted_at is not None or not anticorpo.ativo:
            raise ValueError("Anticorpo não encontrado no catálogo.")

        rodada = (
            await self.session.execute(
                select(RodadaIhq)
                .where(RodadaIhq.exame_id == exame_id, RodadaIhq.deleted_at.is_(None))
                .order_by(RodadaIhq.numero.desc())
            )
        ).scalars().first()
        if rodada is None:
            rodada = RodadaIhq(
                exame_id=exame_id,
                numero=1,
                situacao=IHQ_A_FAZER,
                registrado_por=usuario,
                registrado_em=momento,
            )
            self.session.add(rodada)
            await self.session.flush()

        existente = (
            await self.session.execute(
                select(RodadaIhqAnticorpo).where(
                    RodadaIhqAnticorpo.rodada_id == rodada.id,
                    RodadaIhqAnticorpo.anticorpo_id == anticorpo_id,
                    RodadaIhqAnticorpo.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existente is not None:
            raise ValueError(f"O anticorpo {anticorpo.nome} já faz parte desta rodada.")

        try:
            self.session.add(
                RodadaIhqAnticorpo(
                    rodada_id=rodada.id,
                    anticorpo_id=anticorpo_id,
                )
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        return (await self.obter_detalhe_laudo_ihq(exame_id, usuario))  # type: ignore[return-value]
