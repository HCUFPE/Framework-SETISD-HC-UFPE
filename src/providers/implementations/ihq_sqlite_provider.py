"""Provider SQLAlchemy assíncrono de Imuno-histoquímica (`ap_ihq`, `ap_exames_ihq`)."""

from collections.abc import Sequence
from datetime import datetime, timezone
import json
import re
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from ...helpers.caso_etapa_helper import STATUS_ATIVOS
from ...helpers.ihq_helper import STATUS_RODADA_ABERTAS, TIPOS_BLOCO_IHQ
from ...models.ap_caso_etapa import ApCasoEtapa
from ...models.ap_ihq import (
    ApAnticorpo,
    ApLaboratorioExterno,
    ApRodadaIhq,
    ApRodadaIhqAnticorpo,
)
from ...models.ap_reception import ApCaso, ApExameIhq, ApItemMaterial, ApSolicitacao
from ..interfaces.ihq_provider_interface import IhqProviderInterface


ANTICORPOS_PROVISORIOS: tuple[str, ...] = (
    "HER2",
    "PMS2",
    "MLH1",
    "MSH6",
    "MSH2",
    "P63",
    "Ki-67",
    "RE",
    "RP",
    "CD20",
    "CD3",
    "CD30",
    "CDX2",
    "CK7",
    "CK20",
    "TTF-1",
    "S100",
)

LAB_AC_CAMARGO = "A.C. Camargo Cancer Center"
LAB_DEMO_FICTICIO = "Laboratório de Referência em Patologia (fictício)"
LABORATORIOS_DEMO: tuple[str, ...] = (LAB_AC_CAMARGO, LAB_DEMO_FICTICIO)

_AUTORIA_SISTEMA = {"login": "sistema", "nome": "Carga inicial de desenvolvimento"}
_RESPONSAVEL_IHQ_DEMO = {"login": "nadia.quintela", "nome": "Nádia Quintela"}
# Status de caso anteriores à IHQ-D01, em que o HP ficava parado durante a IHQ.
STATUS_CASO_IHQ_LEGADOS: tuple[str, ...] = ("EM_IHQ", "IHQ_AGUARDANDO_EXTERNO")
_ROTULO_BLOCO_LEGADO = re.compile(r"^BLOCO\s+(?P<rotulo>[A-Z]+\d*)$", re.IGNORECASE)


def _dump(valor: Any) -> str:
    """Serializa estruturas JSON sem escapar acentuação."""
    return json.dumps(valor, ensure_ascii=False, separators=(",", ":"))


def _anticorpo_payload(registro: ApAnticorpo) -> dict[str, Any]:
    """Serializa linha de `ap_anticorpos` em camelCase."""
    return {
        "id": registro.id,
        "nome": registro.nome,
        "sigla": registro.sigla,
        "descricao": registro.descricao,
        "disponivelInternamentePadrao": registro.disponivel_internamente_padrao,
        "ativo": registro.ativo,
        "criadoPor": json.loads(registro.criado_por),
        "criadoEm": registro.criado_em,
        "atualizadoPor": json.loads(registro.atualizado_por),
        "atualizadoEm": registro.atualizado_em,
    }


def _laboratorio_payload(registro: ApLaboratorioExterno) -> dict[str, Any]:
    """Serializa linha de `ap_laboratorios_externos` em camelCase."""
    return {
        "id": registro.id,
        "nome": registro.nome,
        "tipoServico": registro.tipo_servico,
        "contato": registro.contato,
        "ativo": registro.ativo,
        "criadoPor": json.loads(registro.criado_por),
        "criadoEm": registro.criado_em,
        "atualizadoPor": json.loads(registro.atualizado_por),
        "atualizadoEm": registro.atualizado_em,
    }


def _bloco_payload(item: ApItemMaterial, dados: dict[str, Any]) -> dict[str, Any]:
    """Formata um item `BLOCO` ou `CELL_BLOCK` ativo do caso."""
    rotulo_bruto = str(dados.get("rotulo") or item.codigo)
    legado = _ROTULO_BLOCO_LEGADO.match(rotulo_bruto)
    rotulo = legado.group("rotulo").upper() if legado else rotulo_bruto
    return {
        "codigo": item.codigo,
        "casoNumero": item.caso_numero,
        "codigoAmostra": item.codigo_pai,
        "tipoItem": dados.get("tipoItem"),
        "rotulo": rotulo,
        "origem": dados.get("origem", "ROTINA"),
        "status": dados.get("status", "DISPONIVEL"),
        "descricao": dados.get("descricao"),
        "criadoEm": dados.get("criadoEm"),
    }


def _exame_base_payload(
    registro: ApExameIhq, rodadas: list[dict[str, Any]]
) -> dict[str, Any]:
    """Combina o JSON legado com as colunas promovidas e as rodadas normalizadas."""
    payload = json.loads(registro.payload) if registro.payload else {}
    payload["codigoInternoIhq"] = registro.codigo_interno
    payload["casoNumero"] = registro.caso_numero
    payload["solicitacaoId"] = registro.solicitacao_id
    payload["status"] = registro.status
    if registro.concluida_tecnicamente_em is not None:
        payload["concluidaTecnicamenteEm"] = registro.concluida_tecnicamente_em
    obs_tecnica = (
        registro.observacao_tecnica
        if registro.observacao_tecnica is not None
        else payload.get("resultadoTecnico")
    )
    if obs_tecnica is not None:
        payload["observacaoTecnica"] = obs_tecnica
    if registro.solicitacao_complementar_id is not None:
        payload["solicitacaoComplementarId"] = registro.solicitacao_complementar_id
    payload["rodadas"] = rodadas
    return payload


class IhqSqliteProvider(IhqProviderInterface):
    """Persistência APP_DB para catálogos, rodadas e exames de IHQ."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def listar_anticorpos(self, *, somente_ativos: bool = True) -> list[dict[str, Any]]:
        """Lista anticorpos ordenados alfabeticamente."""
        consulta = select(ApAnticorpo).order_by(func.upper(ApAnticorpo.nome).asc())
        if somente_ativos:
            consulta = consulta.where(ApAnticorpo.ativo.is_(True))
        resultado = await self.session.execute(consulta)
        return [_anticorpo_payload(item) for item in resultado.scalars().all()]

    async def buscar_anticorpos_por_ids(self, ids: Sequence[int]) -> list[dict[str, Any]]:
        """Carrega anticorpos pelos identificadores informados."""
        ids_unicos = list(dict.fromkeys(int(item) for item in ids))
        if not ids_unicos:
            return []
        resultado = await self.session.execute(
            select(ApAnticorpo).where(ApAnticorpo.id.in_(ids_unicos))
        )
        por_id = {item.id: _anticorpo_payload(item) for item in resultado.scalars().all()}
        return [por_id[item_id] for item_id in ids_unicos if item_id in por_id]

    async def listar_laboratorios_externos(
        self, *, somente_ativos: bool = True
    ) -> list[dict[str, Any]]:
        """Lista laboratórios externos ordenados alfabeticamente."""
        consulta = select(ApLaboratorioExterno).order_by(
            func.upper(ApLaboratorioExterno.nome).asc()
        )
        if somente_ativos:
            consulta = consulta.where(ApLaboratorioExterno.ativo.is_(True))
        resultado = await self.session.execute(consulta)
        return [_laboratorio_payload(item) for item in resultado.scalars().all()]

    async def listar_rodadas(self, codigo_interno_ihq: str) -> list[dict[str, Any]]:
        """Lista as rodadas de um exame IHQ específico."""
        codigo = codigo_interno_ihq.strip().upper()
        mapa = await self.listar_rodadas_por_exames([codigo])
        return mapa.get(codigo, [])

    async def listar_rodadas_por_exames(
        self, codigos_internos: Sequence[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """Carrega rodadas, laboratórios e anticorpos ativos em consultas em lote (sem N+1)."""
        codigos = list(
            dict.fromkeys(str(c).strip().upper() for c in codigos_internos if str(c).strip())
        )
        por_exame: dict[str, list[dict[str, Any]]] = {codigo: [] for codigo in codigos}
        if not codigos:
            return por_exame

        rodadas_result = await self.session.execute(
            select(ApRodadaIhq, ApLaboratorioExterno.nome)
            .outerjoin(
                ApLaboratorioExterno,
                ApLaboratorioExterno.id == ApRodadaIhq.laboratorio_externo_id,
            )
            .where(ApRodadaIhq.codigo_interno_ihq.in_(codigos))
            .order_by(
                ApRodadaIhq.codigo_interno_ihq.asc(),
                ApRodadaIhq.numero_rodada.asc(),
            )
        )
        linhas_rodadas = rodadas_result.all()
        if not linhas_rodadas:
            return por_exame

        rodada_ids = [rodada.id for rodada, _ in linhas_rodadas]
        anticorpos_result = await self.session.execute(
            select(ApRodadaIhqAnticorpo, ApAnticorpo)
            .join(ApAnticorpo, ApAnticorpo.id == ApRodadaIhqAnticorpo.anticorpo_id)
            .where(
                ApRodadaIhqAnticorpo.rodada_ihq_id.in_(rodada_ids),
                ApRodadaIhqAnticorpo.removido_em.is_(None),
            )
            .order_by(ApRodadaIhqAnticorpo.id.asc())
        )
        anticorpos_por_rodada: dict[int, list[dict[str, Any]]] = {rid: [] for rid in rodada_ids}
        for item, anticorpo in anticorpos_result.all():
            anticorpos_por_rodada[item.rodada_ihq_id].append(
                {
                    "id": item.id,
                    "rodadaIhqId": item.rodada_ihq_id,
                    "anticorpoId": item.anticorpo_id,
                    "nome": anticorpo.nome,
                    "sigla": anticorpo.sigla,
                    "disponibilidadeVerificada": item.disponibilidade_verificada,
                    "observacaoTecnica": item.observacao_tecnica,
                    "status": item.status,
                }
            )

        for rodada, lab_nome in linhas_rodadas:
            por_exame.setdefault(rodada.codigo_interno_ihq, []).append(
                {
                    "id": rodada.id,
                    "codigoInternoIhq": rodada.codigo_interno_ihq,
                    "numeroRodada": rodada.numero_rodada,
                    "viaExecucao": rodada.via_execucao,
                    "laboratorioExternoId": rodada.laboratorio_externo_id,
                    "laboratorioExternoNome": lab_nome,
                    "blocosSelecionados": json.loads(rodada.blocos_selecionados or "[]"),
                    "status": rodada.status,
                    "responsavel": json.loads(rodada.responsavel)
                    if rodada.responsavel
                    else None,
                    "iniciadaEm": rodada.iniciada_em,
                    "enviadaEm": rodada.enviada_em,
                    "recebidaEm": rodada.recebida_em,
                    "concluidaEm": rodada.concluida_em,
                    "observacao": rodada.observacao,
                    "criadoEm": rodada.criado_em,
                    "atualizadoEm": rodada.atualizado_em,
                    "anticorpos": anticorpos_por_rodada.get(rodada.id, []),
                }
            )
        return por_exame

    async def buscar_exame(self, codigo_interno_ihq: str) -> dict[str, Any] | None:
        """Busca exame de IHQ pelo código interno normalizado."""
        codigo = codigo_interno_ihq.strip().upper()
        registro = await self.session.get(ApExameIhq, codigo)
        if registro is None:
            return None
        rodadas = await self.listar_rodadas(codigo)
        return _exame_base_payload(registro, rodadas)

    async def listar_exames_do_caso(self, caso_numero: str) -> list[dict[str, Any]]:
        """Lista exames de IHQ do caso com suas rodadas."""
        numero = caso_numero.strip().upper()
        resultado = await self.session.execute(
            select(ApExameIhq)
            .where(ApExameIhq.caso_numero == numero)
            .order_by(ApExameIhq.codigo_interno.asc())
        )
        exames = list(resultado.scalars().all())
        rodadas_mapa = await self.listar_rodadas_por_exames([e.codigo_interno for e in exames])
        return [
            _exame_base_payload(exame, rodadas_mapa.get(exame.codigo_interno, []))
            for exame in exames
        ]

    async def listar_blocos_ativos_por_casos(
        self, caso_numeros: Sequence[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """Consulta `ap_itens_material` em lote e filtra `BLOCO`/`CELL_BLOCK` ativos em Python."""
        numeros = list(
            dict.fromkeys(str(n).strip().upper() for n in caso_numeros if str(n).strip())
        )
        por_caso: dict[str, list[dict[str, Any]]] = {numero: [] for numero in numeros}
        if not numeros:
            return por_caso

        resultado = await self.session.execute(
            select(ApItemMaterial)
            .where(ApItemMaterial.caso_numero.in_(numeros))
            .order_by(ApItemMaterial.caso_numero.asc(), ApItemMaterial.codigo.asc())
        )
        for item in resultado.scalars().all():
            dados = json.loads(item.payload) if item.payload else {}
            if dados.get("tipoItem") not in TIPOS_BLOCO_IHQ:
                continue
            if dados.get("removidoEm"):
                continue
            if dados.get("status", "DISPONIVEL") == "DESCARTADO_CONFORME_REGRA":
                continue
            por_caso.setdefault(item.caso_numero, []).append(_bloco_payload(item, dados))

        for numero, blocos in por_caso.items():
            por_caso[numero] = sorted(
                blocos, key=lambda b: (str(b.get("criadoEm") or ""), b["codigo"])
            )
        return por_caso

    async def listar_fila(
        self,
        *,
        status_excluidos_exame: Sequence[str],
        status_excluidos_caso: Sequence[str],
        situacao: str | None = None,
    ) -> list[dict[str, Any]]:
        """Carrega fila da IHQ filtrando `ap_exames_ihq.status` em SQL e relações em lote (sem N+1)."""
        sol_caso_alias = aliased(ApSolicitacao)
        filtros = [
            ApExameIhq.status.not_in(list(status_excluidos_exame)),
            ApCaso.status.not_in(list(status_excluidos_caso)),
        ]
        if situacao:
            filtros.append(ApExameIhq.status == situacao)

        resultado = await self.session.execute(
            select(ApExameIhq, ApCaso, ApSolicitacao, sol_caso_alias)
            .join(ApCaso, ApCaso.numero_interno == ApExameIhq.caso_numero)
            .outerjoin(ApSolicitacao, ApSolicitacao.id == ApExameIhq.solicitacao_id)
            .outerjoin(sol_caso_alias, sol_caso_alias.id == ApCaso.solicitacao_id)
            .where(*filtros)
            .order_by(ApExameIhq.codigo_interno.asc())
        )
        linhas = resultado.all()
        if not linhas:
            return []

        codigos_ihq = [exame.codigo_interno for exame, _, _, _ in linhas]
        casos_numeros = [caso.numero_interno for _, caso, _, _ in linhas]

        blocos_por_caso = await self.listar_blocos_ativos_por_casos(casos_numeros)
        rodadas_por_exame = await self.listar_rodadas_por_exames(codigos_ihq)

        ocorrencias_result = await self.session.execute(
            select(ApCasoEtapa)
            .where(
                ApCasoEtapa.etapa == "IHQ",
                ApCasoEtapa.status.in_(STATUS_ATIVOS),
                ApCasoEtapa.codigo_interno_ihq.in_(codigos_ihq),
            )
            .order_by(ApCasoEtapa.sequencia.desc())
        )
        ocorrencia_por_ihq: dict[str, dict[str, Any]] = {}
        for oc in ocorrencias_result.scalars().all():
            if not oc.codigo_interno_ihq or oc.codigo_interno_ihq in ocorrencia_por_ihq:
                continue
            ocorrencia_por_ihq[oc.codigo_interno_ihq] = {
                "id": oc.id,
                "etapa": oc.etapa,
                "sequencia": oc.sequencia,
                "status": oc.status,
                "codigoInternoIhq": oc.codigo_interno_ihq,
                "iniciadaEm": oc.iniciada_em,
                "responsavelInicio": json.loads(oc.responsavel_inicio)
                if oc.responsavel_inicio
                else None,
            }

        itens: list[dict[str, Any]] = []
        for exame, caso, sol_ihq, sol_caso in linhas:
            rodadas = rodadas_por_exame.get(exame.codigo_interno, [])
            caso_payload = json.loads(caso.payload) if caso.payload else {}
            caso_payload.update(
                {
                    "numeroInterno": caso.numero_interno,
                    "tipoExame": caso.tipo_exame,
                    "status": caso.status,
                    "dataEntradaSap": caso.data_entrada,
                }
            )
            sol_ihq_payload = json.loads(sol_ihq.payload) if sol_ihq and sol_ihq.payload else {}
            if sol_ihq is not None:
                sol_ihq_payload["id"] = sol_ihq.id
                sol_ihq_payload["codigoSolicitacao"] = sol_ihq.codigo_solicitacao
                sol_ihq_payload["dataSolicitacao"] = sol_ihq.data_solicitacao
            sol_caso_payload = json.loads(sol_caso.payload) if sol_caso and sol_caso.payload else {}
            if sol_caso is not None:
                sol_caso_payload["id"] = sol_caso.id
                sol_caso_payload["codigoSolicitacao"] = sol_caso.codigo_solicitacao
                sol_caso_payload["dataSolicitacao"] = sol_caso.data_solicitacao

            itens.append(
                {
                    "exame": _exame_base_payload(exame, rodadas),
                    "caso": caso_payload,
                    "solicitacaoIhq": sol_ihq_payload,
                    "solicitacaoCaso": sol_caso_payload,
                    "blocos": blocos_por_caso.get(caso.numero_interno, []),
                    "ocorrencia": ocorrencia_por_ihq.get(exame.codigo_interno),
                }
            )
        return itens

    async def buscar_item_material(self, codigo: str) -> dict[str, Any] | None:
        """Busca item ativo de `ap_itens_material` pelo código normalizado."""
        item = await self.session.get(ApItemMaterial, codigo.strip().upper())
        if item is None:
            return None
        dados = json.loads(item.payload) if item.payload else {}
        if dados.get("removidoEm"):
            return None
        return {
            "codigo": item.codigo,
            "casoNumero": item.caso_numero,
            "codigoPai": item.codigo_pai,
            "tipoItem": dados.get("tipoItem"),
        }

    async def buscar_exames_por_solicitacao_codigo(
        self, codigo_solicitacao: str
    ) -> list[dict[str, Any]]:
        """Lista exames IHQ cuja solicitação AGHU corresponde ao código informado."""
        codigo = codigo_solicitacao.strip().upper()
        resultado = await self.session.execute(
            select(ApExameIhq)
            .join(ApSolicitacao, ApSolicitacao.id == ApExameIhq.solicitacao_id)
            .where(ApSolicitacao.codigo_solicitacao == codigo)
            .order_by(ApExameIhq.codigo_interno.asc())
        )
        exames = list(resultado.scalars().all())
        rodadas_mapa = await self.listar_rodadas_por_exames([e.codigo_interno for e in exames])
        return [
            _exame_base_payload(exame, rodadas_mapa.get(exame.codigo_interno, []))
            for exame in exames
        ]

    async def buscar_rodada(self, rodada_id: int) -> dict[str, Any] | None:
        """Carrega uma rodada pelo ID com seus anticorpos ativos."""
        rodada = await self.session.get(ApRodadaIhq, rodada_id)
        if rodada is None:
            return None
        rodadas = await self.listar_rodadas(rodada.codigo_interno_ihq)
        return next((item for item in rodadas if item["id"] == rodada_id), None)

    async def criar_rodada_interna(
        self,
        *,
        codigo_interno_ihq: str,
        numero_rodada: int,
        blocos_selecionados: Sequence[str],
        anticorpo_ids: Sequence[int],
        responsavel: dict[str, str],
        agora: str,
        observacao: str | None = None,
    ) -> dict[str, Any]:
        """Insere nova rodada interna `EM_EXECUCAO` e anticorpos `INTERNO`/`SOLICITADO`."""
        codigo = codigo_interno_ihq.strip().upper()
        rodada = ApRodadaIhq(
            codigo_interno_ihq=codigo,
            numero_rodada=numero_rodada,
            via_execucao="INTERNA",
            laboratorio_externo_id=None,
            blocos_selecionados=_dump(list(blocos_selecionados)),
            status="EM_EXECUCAO",
            responsavel=_dump(responsavel),
            iniciada_em=agora,
            enviada_em=None,
            recebida_em=None,
            concluida_em=None,
            observacao=observacao,
            criado_em=agora,
            atualizado_em=agora,
        )
        self.session.add(rodada)
        await self.session.flush()

        for anticorpo_id in anticorpo_ids:
            self.session.add(
                ApRodadaIhqAnticorpo(
                    rodada_ihq_id=rodada.id,
                    anticorpo_id=int(anticorpo_id),
                    disponibilidade_verificada="INTERNO",
                    observacao_tecnica=None,
                    status="SOLICITADO",
                    removido_em=None,
                )
            )
        await self.session.flush()
        criada = await self.buscar_rodada(rodada.id)
        if criada is None:
            raise RuntimeError(f"Rodada {rodada.id} não foi encontrada após criação.")
        return criada

    async def atualizar_rodada_interna(
        self,
        *,
        rodada_id: int,
        blocos_selecionados: Sequence[str] | None,
        observacao: str | None,
        atualizar_observacao: bool,
        anticorpos: Sequence[dict[str, Any]] | None,
        remover_anticorpo_ids: Sequence[int],
        agora: str,
    ) -> dict[str, Any] | None:
        """Atualiza campos da rodada `EM_EXECUCAO` e aplica soft delete via `removido_em`."""
        rodada = await self.session.get(ApRodadaIhq, rodada_id)
        if rodada is None or rodada.status != "EM_EXECUCAO":
            return None

        if blocos_selecionados is not None:
            rodada.blocos_selecionados = _dump(list(blocos_selecionados))
        if atualizar_observacao:
            rodada.observacao = observacao
        rodada.atualizado_em = agora

        ativos_result = await self.session.execute(
            select(ApRodadaIhqAnticorpo)
            .where(
                ApRodadaIhqAnticorpo.rodada_ihq_id == rodada_id,
                ApRodadaIhqAnticorpo.removido_em.is_(None),
            )
            .order_by(ApRodadaIhqAnticorpo.id.asc())
        )
        ativos_por_anticorpo = {
            item.anticorpo_id: item for item in ativos_result.scalars().all()
        }
        remover_set = {int(item) for item in remover_anticorpo_ids}

        if anticorpos is not None:
            mantidos_ids = {
                int(item["anticorpoId"])
                for item in anticorpos
                if int(item["anticorpoId"]) not in remover_set
            }
            for anticorpo_id, linha in ativos_por_anticorpo.items():
                if anticorpo_id not in mantidos_ids:
                    linha.removido_em = agora

            for item in anticorpos:
                anticorpo_id = int(item["anticorpoId"])
                if anticorpo_id in remover_set:
                    continue
                obs_item = item.get("observacaoTecnica")
                obs_limpa = obs_item.strip() if isinstance(obs_item, str) and obs_item.strip() else None
                status_item = str(item.get("status") or "SOLICITADO").strip().upper()
                if anticorpo_id in ativos_por_anticorpo:
                    existente = ativos_por_anticorpo[anticorpo_id]
                    existente.status = status_item
                    existente.observacao_tecnica = obs_limpa
                else:
                    self.session.add(
                        ApRodadaIhqAnticorpo(
                            rodada_ihq_id=rodada_id,
                            anticorpo_id=anticorpo_id,
                            disponibilidade_verificada="INTERNO",
                            observacao_tecnica=obs_limpa,
                            status=status_item,
                            removido_em=None,
                        )
                    )
        elif remover_set:
            for anticorpo_id, linha in ativos_por_anticorpo.items():
                if anticorpo_id in remover_set:
                    linha.removido_em = agora

        await self.session.flush()
        return await self.buscar_rodada(rodada_id)

    async def concluir_rodada(
        self,
        *,
        rodada_id: int,
        agora: str,
        observacao: str | None = None,
        atualizar_observacao: bool = False,
    ) -> dict[str, Any] | None:
        """Transita rodada `EM_EXECUCAO` -> `CONCLUIDA` de forma condicional."""
        valores: dict[str, Any] = {
            "status": "CONCLUIDA",
            "concluida_em": agora,
            "atualizado_em": agora,
        }
        if atualizar_observacao:
            valores["observacao"] = observacao
        resultado = await self.session.execute(
            update(ApRodadaIhq)
            .where(ApRodadaIhq.id == rodada_id, ApRodadaIhq.status == "EM_EXECUCAO")
            .values(**valores)
        )
        if resultado.rowcount != 1:
            return None
        rodada = await self.session.get(ApRodadaIhq, rodada_id)
        if rodada is not None:
            await self.session.refresh(rodada)
        return await self.buscar_rodada(rodada_id)

    async def cancelar_rodadas_abertas(
        self, codigo_interno_ihq: str, *, agora: str
    ) -> list[dict[str, Any]]:
        """Cancela rodadas `PLANEJADA`/`EM_EXECUCAO`/`AGUARDANDO_RESULTADO` (cancelamento do exame)."""
        codigo = codigo_interno_ihq.strip().upper()
        abertas = [
            rodada
            for rodada in await self.listar_rodadas(codigo)
            if rodada["status"] in STATUS_RODADA_ABERTAS
        ]
        if not abertas:
            return []
        await self.session.execute(
            update(ApRodadaIhq)
            .where(
                ApRodadaIhq.codigo_interno_ihq == codigo,
                ApRodadaIhq.status.in_(STATUS_RODADA_ABERTAS),
            )
            .values(status="CANCELADA", atualizado_em=agora)
        )
        await self.session.flush()
        for rodada in (
            await self.session.execute(
                select(ApRodadaIhq).where(ApRodadaIhq.id.in_([r["id"] for r in abertas]))
            )
        ).scalars():
            await self.session.refresh(rodada)
        return abertas

    async def sincronizar_resumo_exame(
        self,
        codigo_interno_ihq: str,
        *,
        anticorpos: Sequence[str],
        novo_status: str | None = None,
    ) -> dict[str, Any] | None:
        """Atualiza lista resumida de anticorpos no `payload` e status consolidado do exame."""
        codigo = codigo_interno_ihq.strip().upper()
        registro = await self.session.get(ApExameIhq, codigo)
        if registro is None:
            return None
        payload = json.loads(registro.payload) if registro.payload else {}
        payload["codigoInternoIhq"] = codigo
        payload["anticorpos"] = list(anticorpos)
        if novo_status is not None:
            registro.status = novo_status
            payload["status"] = novo_status
        registro.payload = _dump(payload)
        await self.session.flush()
        rodadas = await self.listar_rodadas(codigo)
        return _exame_base_payload(registro, rodadas)

    async def atualizar_status_exame(
        self,
        codigo_interno_ihq: str,
        novo_status: str,
        *,
        status_esperado: str | None = None,
        concluida_tecnicamente_em: str | None = None,
        observacao_tecnica: str | None = None,
        atualizar_conclusao: bool = False,
    ) -> dict[str, Any] | None:
        """Atualiza status (e opcionalmente conclusão técnica) mantendo `payload` sincronizado."""
        codigo = codigo_interno_ihq.strip().upper()
        registro = await self.session.get(ApExameIhq, codigo)
        if registro is None:
            return None
        if status_esperado is not None and registro.status != status_esperado:
            return None

        payload = json.loads(registro.payload) if registro.payload else {}
        payload["codigoInternoIhq"] = codigo
        payload["status"] = novo_status
        valores: dict[str, Any] = {"status": novo_status}
        if atualizar_conclusao:
            valores["concluida_tecnicamente_em"] = concluida_tecnicamente_em
            valores["observacao_tecnica"] = observacao_tecnica
            if concluida_tecnicamente_em is not None:
                payload["concluidaTecnicamenteEm"] = concluida_tecnicamente_em
            if observacao_tecnica is not None:
                payload["observacaoTecnica"] = observacao_tecnica
        valores["payload"] = _dump(payload)

        filtros = [ApExameIhq.codigo_interno == codigo]
        if status_esperado is not None:
            filtros.append(ApExameIhq.status == status_esperado)

        resultado = await self.session.execute(
            update(ApExameIhq).where(*filtros).values(**valores)
        )
        if resultado.rowcount != 1:
            return None
        await self.session.refresh(registro)
        rodadas = await self.listar_rodadas(codigo)
        return _exame_base_payload(registro, rodadas)

    async def _liberar_hp_legado_para_microscopia(self, casos_com_ihq: Sequence[str]) -> int:
        """Aplica IHQ-D01 aos casos da carga antiga parados em `EM_IHQ`/`IHQ_AGUARDANDO_EXTERNO`.

        O HP segue para a Microscopia em paralelo à IHQ: o caso passa a `EM_MICROSCOPIA`,
        ganha uma ocorrência `MICROSCOPIA` pendente (entrada = fim do Processamento) e a
        ocorrência `IHQ` vinculada ao exame permanece aberta. Idempotente: só atua sobre
        casos ainda nos status legados, como já ocorre com `HP-0005/26` na carga demo.
        """
        if not casos_com_ihq:
            return 0
        casos = (
            await self.session.execute(
                select(ApCaso).where(
                    ApCaso.numero_interno.in_(list(casos_com_ihq)),
                    ApCaso.tipo_exame == "HP",
                    ApCaso.status.in_(STATUS_CASO_IHQ_LEGADOS),
                )
            )
        ).scalars().all()
        liberados = 0
        for caso in casos:
            etapas = (
                await self.session.execute(
                    select(ApCasoEtapa)
                    .where(ApCasoEtapa.caso_numero == caso.numero_interno)
                    .order_by(ApCasoEtapa.sequencia.asc())
                )
            ).scalars().all()
            microscopia_ativa = any(
                e.etapa == "MICROSCOPIA" and e.status in STATUS_ATIVOS for e in etapas
            )
            payload = json.loads(caso.payload) if caso.payload else {}
            fim_processamento = next(
                (
                    e.concluida_em
                    for e in reversed(etapas)
                    if e.etapa == "PROCESSAMENTO" and e.concluida_em
                ),
                None,
            )
            entrada_microscopia = (
                fim_processamento
                or payload.get("etapaAtualDesde")
                or datetime.now(timezone.utc).isoformat()
            )
            if not microscopia_ativa:
                self.session.add(
                    ApCasoEtapa(
                        caso_numero=caso.numero_interno,
                        etapa="MICROSCOPIA",
                        sequencia=max((e.sequencia for e in etapas), default=0) + 1,
                        status="PENDENTE",
                        origem_execucao="INTERNA",
                        criado_em=entrada_microscopia,
                    )
                )
            caso.status = "EM_MICROSCOPIA"
            payload["status"] = "EM_MICROSCOPIA"
            payload["etapaAtual"] = "MICROSCOPIA"
            payload["etapaAtualDesde"] = entrada_microscopia
            caso.payload = _dump(payload)
            liberados += 1
        if liberados:
            await self.session.flush()
        return liberados

    async def sincronizar_ihqs_legadas(self) -> int:
        """Normaliza catálogos provisórios e os 3 exames IHQ legados da demo em dev/test."""
        agora = datetime.now(timezone.utc).isoformat()
        autoria = _dump(_AUTORIA_SISTEMA)
        alteracoes = 0

        existentes_anticorpos = {
            item.nome.upper(): item
            for item in (await self.session.execute(select(ApAnticorpo))).scalars().all()
        }
        for nome in ANTICORPOS_PROVISORIOS:
            if nome.upper() in existentes_anticorpos:
                continue
            novo_anticorpo = ApAnticorpo(
                nome=nome,
                sigla=nome,
                descricao=None,
                disponivel_internamente_padrao=True,
                ativo=True,
                criado_por=autoria,
                criado_em=agora,
                atualizado_por=autoria,
                atualizado_em=agora,
            )
            self.session.add(novo_anticorpo)
            existentes_anticorpos[nome.upper()] = novo_anticorpo
            alteracoes += 1

        existentes_labs = {
            item.nome.upper(): item
            for item in (
                await self.session.execute(select(ApLaboratorioExterno))
            ).scalars().all()
        }
        for nome_lab in LABORATORIOS_DEMO:
            if nome_lab.upper() in existentes_labs:
                continue
            novo_lab = ApLaboratorioExterno(
                nome=nome_lab,
                tipo_servico="IHQ terceirizada",
                contato=None,
                ativo=True,
                criado_por=autoria,
                criado_em=agora,
                atualizado_por=autoria,
                atualizado_em=agora,
            )
            self.session.add(novo_lab)
            existentes_labs[nome_lab.upper()] = novo_lab
            alteracoes += 1

        if alteracoes:
            await self.session.flush()

        exames = list(
            (
                await self.session.execute(
                    select(ApExameIhq).order_by(ApExameIhq.codigo_interno.asc())
                )
            )
            .scalars()
            .all()
        )
        if not exames:
            return alteracoes

        exames_por_caso: dict[str, list[ApExameIhq]] = {}
        for exame in exames:
            exames_por_caso.setdefault(exame.caso_numero, []).append(exame)
            payload = json.loads(exame.payload) if exame.payload else {}
            mudou_exame = False
            status_payload = str(payload.get("status") or "SOLICITADA").strip() or "SOLICITADA"
            if exame.status == "SOLICITADA" and status_payload != "SOLICITADA":
                exame.status = status_payload
                mudou_exame = True
            obs_legada = payload.get("observacaoTecnica") or payload.get("resultadoTecnico")
            if exame.observacao_tecnica is None and obs_legada:
                exame.observacao_tecnica = obs_legada
                mudou_exame = True
            if obs_legada and "observacaoTecnica" not in payload:
                payload["observacaoTecnica"] = exame.observacao_tecnica
                exame.payload = _dump(payload)
                mudou_exame = True
            concluida_payload = payload.get("concluidaTecnicamenteEm")
            if exame.concluida_tecnicamente_em is None and concluida_payload:
                exame.concluida_tecnicamente_em = concluida_payload
                mudou_exame = True
            if mudou_exame:
                alteracoes += 1

        etapas_ihq_sem_vinculo = (
            await self.session.execute(
                select(ApCasoEtapa).where(
                    ApCasoEtapa.etapa == "IHQ",
                    ApCasoEtapa.codigo_interno_ihq.is_(None),
                )
            )
        ).scalars().all()
        conclusao_etapa_por_ihq: dict[str, ApCasoEtapa] = {}
        for etapa_ihq in etapas_ihq_sem_vinculo:
            candidatos = exames_por_caso.get(etapa_ihq.caso_numero, [])
            if len(candidatos) == 1:
                etapa_ihq.codigo_interno_ihq = candidatos[0].codigo_interno
                conclusao_etapa_por_ihq[candidatos[0].codigo_interno] = etapa_ihq
                alteracoes += 1

        todas_etapas_ihq = (
            await self.session.execute(
                select(ApCasoEtapa).where(ApCasoEtapa.codigo_interno_ihq.is_not(None))
            )
        ).scalars().all()
        for etapa_ihq in todas_etapas_ihq:
            if etapa_ihq.codigo_interno_ihq:
                conclusao_etapa_por_ihq.setdefault(etapa_ihq.codigo_interno_ihq, etapa_ihq)

        alteracoes += await self._liberar_hp_legado_para_microscopia(
            list(exames_por_caso.keys())
        )

        cenarios_demo: tuple[dict[str, Any], ...] = (
            {
                "codigo": "IH-0001/26",
                "via_execucao": "INTERNA",
                "status_rodada": "CONCLUIDA",
                "laboratorio_nome": None,
                "sufixo_bloco": "-A",
                "anticorpos": ("CK7", "CK20", "CDX2"),
                "disponibilidade": "INTERNO",
                "status_anticorpo": "EXECUTADO",
                "iniciada_padrao": "2026-11-03T01:20:00.000Z",
                "enviada_em": None,
                "concluida_padrao": "2026-11-06T20:00:00.000Z",
            },
            {
                "codigo": "IH-0002/26",
                "via_execucao": "EXTERNA",
                "status_rodada": "AGUARDANDO_RESULTADO",
                "laboratorio_nome": LAB_DEMO_FICTICIO,
                "sufixo_bloco": "-A",
                "anticorpos": ("HER2",),
                "disponibilidade": "EXTERNO",
                "status_anticorpo": "SOLICITADO",
                "iniciada_padrao": "2026-11-06T13:22:17.142Z",
                "enviada_em": "2026-11-06T13:22:17.142Z",
                "concluida_padrao": None,
            },
            {
                "codigo": "IH-0003/26",
                "via_execucao": "INTERNA",
                "status_rodada": "EM_EXECUCAO",
                "laboratorio_nome": None,
                "sufixo_bloco": "-B",
                "anticorpos": ("CD20", "CD3", "Ki-67"),
                "disponibilidade": "INTERNO",
                "status_anticorpo": "SOLICITADO",
                "iniciada_padrao": "2026-11-08T20:54:51.428Z",
                "enviada_em": None,
                "concluida_padrao": None,
            },
        )

        exames_por_codigo = {e.codigo_interno: e for e in exames}
        codigos_alvo = [
            c["codigo"] for c in cenarios_demo if c["codigo"] in exames_por_codigo
        ]
        if not codigos_alvo:
            await self.session.flush()
            return alteracoes

        rodadas_existentes = set(
            (
                await self.session.execute(
                    select(ApRodadaIhq.codigo_interno_ihq)
                    .where(ApRodadaIhq.codigo_interno_ihq.in_(codigos_alvo))
                    .distinct()
                )
            )
            .scalars()
            .all()
        )
        blocos_por_caso = await self.listar_blocos_ativos_por_casos(
            [exames_por_codigo[codigo].caso_numero for codigo in codigos_alvo]
        )

        for cenario in cenarios_demo:
            codigo = cenario["codigo"]
            exame = exames_por_codigo.get(codigo)
            if exame is None or codigo in rodadas_existentes:
                continue

            etapa_ihq = conclusao_etapa_por_ihq.get(codigo)
            iniciada_em = (
                (etapa_ihq.iniciada_em if etapa_ihq and etapa_ihq.iniciada_em else None)
                or cenario["iniciada_padrao"]
            )
            concluida_em = (
                (etapa_ihq.concluida_em if etapa_ihq and etapa_ihq.concluida_em else None)
                or cenario["concluida_padrao"]
            )
            if codigo == "IH-0001/26" and exame.concluida_tecnicamente_em is None and concluida_em:
                exame.concluida_tecnicamente_em = concluida_em
                payload = json.loads(exame.payload) if exame.payload else {}
                payload["concluidaTecnicamenteEm"] = concluida_em
                exame.payload = _dump(payload)

            blocos_caso = blocos_por_caso.get(exame.caso_numero, [])
            preferido = next(
                (b["codigo"] for b in blocos_caso if b["codigo"].endswith(cenario["sufixo_bloco"])),
                blocos_caso[0]["codigo"] if blocos_caso else None,
            )
            blocos_selecionados = [preferido] if preferido else []

            lab_id = None
            if cenario["laboratorio_nome"]:
                lab = existentes_labs[cenario["laboratorio_nome"].upper()]
                lab_id = lab.id

            rodada = ApRodadaIhq(
                codigo_interno_ihq=codigo,
                numero_rodada=1,
                via_execucao=cenario["via_execucao"],
                laboratorio_externo_id=lab_id,
                blocos_selecionados=_dump(blocos_selecionados),
                status=cenario["status_rodada"],
                responsavel=_dump(_RESPONSAVEL_IHQ_DEMO),
                iniciada_em=iniciada_em,
                enviada_em=cenario["enviada_em"],
                recebida_em=None,
                concluida_em=concluida_em,
                observacao=exame.observacao_tecnica if codigo == "IH-0001/26" else None,
                criado_em=iniciada_em or agora,
                atualizado_em=concluida_em or iniciada_em or agora,
            )
            self.session.add(rodada)
            await self.session.flush()

            for nome_anticorpo in cenario["anticorpos"]:
                anticorpo = existentes_anticorpos[nome_anticorpo.upper()]
                self.session.add(
                    ApRodadaIhqAnticorpo(
                        rodada_ihq_id=rodada.id,
                        anticorpo_id=anticorpo.id,
                        disponibilidade_verificada=cenario["disponibilidade"],
                        observacao_tecnica=None,
                        status=cenario["status_anticorpo"],
                        removido_em=None,
                    )
                )
            alteracoes += 1

        await self.session.flush()
        return alteracoes
