"""Controller da fila e chegada da bancada de Imuno-histoquímica (`/api/ap/ihq`)."""

import unicodedata
from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.aghu_barcode_helper import extrair_codigo_e_amostra, prefixo_literal_alternativo
from ..helpers.audit_helper import registrar_auditoria
from ..helpers.ihq_helper import (
    STATUS_EXAME_ENCERRADOS,
    exame_imutavel,
    resumo_anticorpos_rodadas,
)
from ..providers.interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface
from ..providers.interfaces.ihq_provider_interface import IhqProviderInterface
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface
from ..schemas.ihq import SituacaoFilaIhq
from .etapa_setor_controller import STATUS_FORA_DA_FILA
from .reception_controller import (
    _evento_historico,
    agora_iso,
    normalizar_codigo,
    responsavel_autenticado,
)


SETOR_IHQ = "IHQ"


def _normalizar_busca(texto: str) -> str:
    """Remove acentos e normaliza em maiúsculas para busca textual tolerante."""
    decomposto = unicodedata.normalize("NFD", texto.strip())
    sem_acentos = "".join(ch for ch in decomposto if unicodedata.category(ch) != "Mn")
    return sem_acentos.upper()


def _item_fila_ihq(registro: dict[str, Any]) -> dict[str, Any]:
    """Projeta linha consolidada de `GET /api/ap/ihq/fila` no formato camelCase."""
    exame = registro["exame"]
    caso = registro["caso"]
    sol_ihq = registro["solicitacaoIhq"]
    sol_caso = registro["solicitacaoCaso"]
    blocos = registro["blocos"]
    ocorrencia = registro["ocorrencia"]
    rodadas = exame.get("rodadas") or []

    anticorpos = resumo_anticorpos_rodadas(rodadas) or list(exame.get("anticorpos") or [])
    laboratorio_externo = next(
        (
            r.get("laboratorioExternoNome")
            for r in reversed(rodadas)
            if r.get("viaExecucao") == "EXTERNA" and r.get("laboratorioExternoNome")
        ),
        exame.get("laboratorioExterno"),
    )
    recebida_em = (
        exame.get("recebidaEm")
        or sol_ihq.get("dataSolicitacao")
        or caso.get("dataEntradaSap")
        or ""
    )

    return {
        "codigoInternoIhq": exame["codigoInternoIhq"],
        "casoNumero": caso["numeroInterno"],
        "tipoExameOrigem": caso["tipoExame"],
        "statusCaso": caso["status"],
        "status": exame["status"],
        "solicitacaoAghuCodigo": exame.get("solicitacaoAghuCodigo")
        or sol_ihq.get("codigoSolicitacao")
        or "",
        "codigoSolicitacaoCaso": sol_caso.get("codigoSolicitacao") or "",
        "nomePaciente": sol_caso.get("nomePaciente") or sol_ihq.get("nomePaciente") or "",
        "prontuario": sol_caso.get("prontuario") or sol_ihq.get("prontuario") or "",
        "procedimento": caso.get("procedimento") or "",
        "urgente": bool(caso.get("urgente")),
        "recebidaEm": recebida_em,
        "quantidadeBlocos": len(blocos),
        "possuiBlocos": len(blocos) > 0,
        "quantidadeRodadas": len(rodadas),
        "anticorpos": anticorpos,
        "laboratorioExterno": laboratorio_externo,
        "iniciadaEm": ocorrencia.get("iniciadaEm") if ocorrencia else None,
        "responsavel": ocorrencia.get("responsavelInicio") if ocorrencia else None,
    }


def _ordem_fila_ihq(item: dict[str, Any]) -> tuple[bool, str, str]:
    """Urgentes primeiro (`urgente DESC`); em seguida, `recebidaEm ASC` e código interno."""
    return (not item["urgente"], item["recebidaEm"] or "", item["codigoInternoIhq"])


class IhqController:
    """Orquestra fila de trabalho e chegada na bancada de Imuno-histoquímica."""

    def __init__(
        self,
        ihq: IhqProviderInterface,
        casos: ReceptionProviderInterface,
        etapas: CasoEtapaProviderInterface,
        session: AsyncSession,
    ):
        self.ihq = ihq
        self.casos = casos
        self.etapas = etapas
        self.session = session

    async def listar_fila(
        self,
        *,
        situacao: SituacaoFilaIhq = "TODAS",
        somente_urgentes: bool = False,
        busca: str | None = None,
    ) -> list[dict[str, Any]]:
        """Lista exames IHQ ativos ordenados por urgência e data de recebimento mais antiga."""
        registros = await self.ihq.listar_fila(
            status_excluidos_exame=STATUS_EXAME_ENCERRADOS,
            status_excluidos_caso=tuple(STATUS_FORA_DA_FILA),
            situacao=None if situacao == "TODAS" else situacao,
        )
        itens = [_item_fila_ihq(registro) for registro in registros]
        if somente_urgentes:
            itens = [item for item in itens if item["urgente"]]
        if busca and busca.strip():
            termo = _normalizar_busca(busca)
            itens = [item for item in itens if self._corresponde_busca(item, termo)]
        return sorted(itens, key=_ordem_fila_ihq)

    def _corresponde_busca(self, item: dict[str, Any], termo_normalizado: str) -> bool:
        """Verifica se o termo aparece nos identificadores, paciente ou anticorpos do item."""
        campos = [
            item.get("codigoInternoIhq"),
            item.get("casoNumero"),
            item.get("solicitacaoAghuCodigo"),
            item.get("codigoSolicitacaoCaso"),
            item.get("prontuario"),
            item.get("nomePaciente"),
            *(item.get("anticorpos") or []),
        ]
        return any(
            termo_normalizado in _normalizar_busca(str(valor))
            for valor in campos
            if valor
        )

    async def _selecionar_ihq_do_caso(self, numero_caso: str) -> dict[str, Any]:
        """Resolve a IHQ de um caso; responde 409 listando códigos se houver >1 IHQ ativa."""
        exames = await self.ihq.listar_exames_do_caso(numero_caso)
        if not exames:
            raise HTTPException(
                status_code=404,
                detail=f"O caso {numero_caso} não possui exame de IHQ vinculado.",
            )
        return self._desambiguar_exames(exames, f"O caso {numero_caso}")

    def _desambiguar_exames(
        self, exames: list[dict[str, Any]], contexto: str
    ) -> dict[str, Any]:
        """Seleciona a única IHQ ativa, lista códigos em 409 se ambíguo ou devolve encerrada."""
        ativos = [exame for exame in exames if not exame_imutavel(exame["status"])]
        if len(ativos) == 1:
            return ativos[0]
        if len(ativos) > 1:
            codigos = ", ".join(sorted(exame["codigoInternoIhq"] for exame in ativos))
            raise HTTPException(
                status_code=409,
                detail=(
                    f"{contexto} possui mais de uma IHQ ativa ({codigos}). "
                    "Informe o código interno da IHQ desejada."
                ),
            )
        return exames[-1]

    async def _resolver_exame(self, codigo: str) -> dict[str, Any]:
        """Resolve leitura na ordem: (1) IH, (2) caso origem, (3) item material, (4) AGHU."""
        leitura = normalizar_codigo(codigo)
        if not leitura:
            raise HTTPException(
                status_code=422, detail="Informe o código lido ou o código interno da IHQ."
            )

        # 1. Código interno da própria IHQ (ex.: IH-0003/26)
        exame = await self.ihq.buscar_exame(leitura)
        if exame is not None:
            return exame

        # 2. Número interno do caso de origem (ex.: HP-0007/26)
        caso = await self.casos.buscar_caso(leitura)
        if caso is not None:
            return await self._selecionar_ihq_do_caso(caso["numeroInterno"])

        # 3. Código de item em `ap_itens_material` (amostra, bloco/cassete ou lâmina)
        item_material = await self.ihq.buscar_item_material(leitura)
        if item_material is not None:
            return await self._selecionar_ihq_do_caso(item_material["casoNumero"])

        # 4. Etiqueta AGHU (da própria IHQ ou do caso de origem) via `aghu_barcode_helper`
        codigo_solicitacao, _ = extrair_codigo_e_amostra(leitura)
        alternativo = prefixo_literal_alternativo(leitura, codigo_solicitacao)
        codigos_tentativa = [codigo_solicitacao]
        if alternativo:
            codigos_tentativa.append(alternativo)

        for codigo_aghu in codigos_tentativa:
            exames_por_aghu = await self.ihq.buscar_exames_por_solicitacao_codigo(codigo_aghu)
            if exames_por_aghu:
                return self._desambiguar_exames(
                    exames_por_aghu, f"A solicitação AGHU {codigo_aghu}"
                )

        for codigo_aghu in codigos_tentativa:
            grupos = await self.casos.listar_exames_da_solicitacao(codigo_aghu)
            if not grupos:
                continue
            codigos_ihq = [
                str(grupo["ihqCodigo"]).strip().upper()
                for grupo in grupos
                if grupo.get("ihqCodigo")
            ]
            if codigos_ihq:
                exames_encontrados = [
                    ex
                    for cod in dict.fromkeys(codigos_ihq)
                    if (ex := await self.ihq.buscar_exame(cod)) is not None
                ]
                if exames_encontrados:
                    return self._desambiguar_exames(
                        exames_encontrados, f"A solicitação AGHU {codigo_aghu}"
                    )
            casos_da_sol = [
                str(grupo["casoNumero"]).strip().upper()
                for grupo in grupos
                if grupo.get("casoNumero")
            ]
            for numero_caso in dict.fromkeys(casos_da_sol):
                exames_do_caso = await self.ihq.listar_exames_do_caso(numero_caso)
                if exames_do_caso:
                    return self._desambiguar_exames(exames_do_caso, f"O caso {numero_caso}")

        raise HTTPException(
            status_code=404,
            detail=f"Nenhum exame de IHQ encontrado para o código {leitura}.",
        )

    async def registrar_chegada(
        self, codigo: str, usuario: dict[str, Any], ip: str | None
    ) -> dict[str, Any]:
        """Registra chegada na bancada de IHQ preservando `ApCaso.status` (idempotente em andamento)."""
        exame = await self._resolver_exame(codigo)
        codigo_ihq = exame["codigoInternoIhq"]
        numero_caso = exame["casoNumero"]

        caso = await self.casos.buscar_caso(numero_caso)
        if caso is None:
            raise HTTPException(
                status_code=404, detail=f"Caso de origem {numero_caso} não encontrado."
            )
        if caso["status"] in STATUS_FORA_DA_FILA:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"O caso de origem {numero_caso} está em status {caso['status']} "
                    "e não permite registro de chegada na IHQ."
                ),
            )
        if exame_imutavel(exame["status"]):
            raise HTTPException(
                status_code=409,
                detail=(
                    f"O exame {codigo_ihq} está em status {exame['status']} "
                    "e não aceita registro de chegada."
                ),
            )

        if exame["status"] != "SOLICITADA":
            ocorrencia_ativa = await self.etapas.buscar_ocorrencia_ativa(
                numero_caso, "IHQ", codigo_interno_ihq=codigo_ihq
            )
            return {
                "registrada": False,
                "exame": exame,
                "ocorrencia": ocorrencia_ativa,
                "assumidoPor": ocorrencia_ativa.get("responsavelInicio")
                if ocorrencia_ativa
                else None,
                "caso": caso,
            }

        responsavel = responsavel_autenticado(usuario)
        agora = agora_iso()
        status_anterior = exame["status"]

        exame_atualizado = await self.ihq.atualizar_status_exame(
            codigo_ihq,
            "EM_EXECUCAO_INTERNA",
            status_esperado="SOLICITADA",
        )
        if exame_atualizado is None:
            # Outra chegada concorrente já mudou o status: responde de forma idempotente.
            exame_atual = await self.ihq.buscar_exame(codigo_ihq) or exame
            if exame_imutavel(exame_atual["status"]):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"O exame {codigo_ihq} está em status {exame_atual['status']} "
                        "e não aceita registro de chegada."
                    ),
                )
            ocorrencia_ativa = await self.etapas.buscar_ocorrencia_ativa(
                numero_caso, "IHQ", codigo_interno_ihq=codigo_ihq
            )
            return {
                "registrada": False,
                "exame": exame_atual,
                "ocorrencia": ocorrencia_ativa,
                "assumidoPor": ocorrencia_ativa.get("responsavelInicio")
                if ocorrencia_ativa
                else None,
                "caso": caso,
            }

        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(
            numero_caso, "IHQ", codigo_interno_ihq=codigo_ihq
        )
        ocorrencia_anterior = dict(ocorrencia) if ocorrencia else None
        if ocorrencia is None:
            ocorrencia = await self.etapas.abrir_ocorrencia(
                numero_caso, "IHQ", codigo_interno_ihq=codigo_ihq
            )
        if ocorrencia["status"] == "PENDENTE":
            iniciada = await self.etapas.iniciar_ocorrencia(
                ocorrencia["id"], responsavel, agora
            )
            ocorrencia = iniciada or ocorrencia

        # Regra provisória de independência do HP: não altera ApCaso.status nem etapaAtual.
        await self.casos.adicionar_historico(
            numero_caso,
            _evento_historico(
                responsavel,
                "ETAPA_RECEBIDA",
                f"Chegada registrada na IHQ ({codigo_ihq})",
                f"Exame {codigo_ihq} assumido na bancada por {responsavel['nome']}.",
                setor=SETOR_IHQ,
                ocorrido_em=agora,
            ),
        )
        try:
            await registrar_auditoria(
                db=self.session,
                usuario=responsavel["login"],
                categoria="NEGOCIO_CLINICO",
                acao="IHQ_CHEGADA_REGISTRADA",
                recurso=f"exame_ihq:{codigo_ihq}",
                dados_anteriores={
                    "status": status_anterior,
                    "casoNumero": numero_caso,
                    "ocorrencia": ocorrencia_anterior,
                },
                dados_novos={
                    "status": exame_atualizado["status"],
                    "casoNumero": numero_caso,
                    "ocorrencia": ocorrencia,
                },
                ip_origem=ip,
            )
        except Exception:
            await self.session.rollback()
            raise

        return {
            "registrada": True,
            "exame": await self.ihq.buscar_exame(codigo_ihq) or exame_atualizado,
            "ocorrencia": ocorrencia,
            "assumidoPor": responsavel,
            "caso": await self.casos.buscar_caso(numero_caso) or caso,
        }
