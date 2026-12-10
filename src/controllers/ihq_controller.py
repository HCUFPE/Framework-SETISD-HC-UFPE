"""Controller da fila e chegada da bancada de Imuno-histoquímica (`/api/ap/ihq`)."""

from datetime import datetime, timezone
import unicodedata
from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.aghu_barcode_helper import extrair_codigo_e_amostra, prefixo_literal_alternativo
from ..helpers.audit_helper import registrar_auditoria
from ..helpers.caso_etapa_helper import ler_retorno
from ..helpers.ihq_helper import (
    STATUS_ANTICORPO_PENDENTES_CONCLUSAO,
    STATUS_EXAME_ENCERRADOS,
    STATUS_RODADA_ABERTAS,
    derivar_status_exame,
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


def _dias_desde(instante: str | None, agora: datetime) -> int | None:
    """Dias inteiros decorridos desde um instante ISO 8601; None se ausente ou inválido."""
    if not instante:
        return None
    try:
        inicio = datetime.fromisoformat(str(instante).replace("Z", "+00:00"))
    except ValueError:
        return None
    if inicio.tzinfo is None:
        inicio = inicio.replace(tzinfo=timezone.utc)
    return max(0, (agora - inicio).days)


def _envio_externo_aberto(rodadas: list[dict[str, Any]]) -> str | None:
    """Data de envio da rodada externa mais recente ainda aguardando resultado."""
    return next(
        (
            r.get("enviadaEm") or r.get("iniciadaEm")
            for r in reversed(rodadas)
            if r.get("viaExecucao") == "EXTERNA" and r.get("status") == "AGUARDANDO_RESULTADO"
        ),
        None,
    )


def _item_fila_ihq(registro: dict[str, Any], agora: datetime | None = None) -> dict[str, Any]:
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
        "statusCasoOrigem": caso["status"],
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
        "quantidadeAnticorpos": len(anticorpos),
        "laboratorioExterno": laboratorio_externo,
        "diasAguardandoExterno": (
            _dias_desde(_envio_externo_aberto(rodadas), agora or datetime.now(timezone.utc))
            if exame["status"] == "AGUARDANDO_EXTERNO"
            else None
        ),
        "retorno": ler_retorno(ocorrencia.get("observacao")) if ocorrencia else None,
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
        agora = datetime.now(timezone.utc)
        itens = [_item_fila_ihq(registro, agora) for registro in registros]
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

        if exame["status"] == "SOLICITADA":
            blocos = (await self.ihq.listar_blocos_ativos_por_casos([numero_caso])).get(
                numero_caso, []
            )
            if not blocos:
                # IHQ-0019: sem bloco ativo do HP não há material físico para a bancada.
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"O exame {codigo_ihq} está aguardando blocos do HP: o caso {numero_caso} "
                        "ainda não possui bloco ativo. Registre a chegada após o Processamento."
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

    # --- Bancada, rodadas internas e conclusão técnica (IHQ-0003) ------------------

    async def _carregar_exame_e_caso(
        self, codigo_interno_ihq: str
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Busca exame IHQ e seu caso de origem; responde 404 se ausente."""
        codigo = normalizar_codigo(codigo_interno_ihq)
        exame = await self.ihq.buscar_exame(codigo)
        if exame is None:
            raise HTTPException(
                status_code=404, detail=f"Exame IHQ {codigo} não encontrado."
            )
        caso = await self.casos.buscar_caso(exame["casoNumero"])
        if caso is None:
            raise HTTPException(
                status_code=404,
                detail=f"Caso de origem {exame['casoNumero']} não encontrado.",
            )
        return exame, caso

    def _exigir_exame_editavel(self, exame: dict[str, Any], caso: dict[str, Any]) -> None:
        """Aplica imutabilidade 409 e bloqueios de caso/chegada antes de mutações na bancada."""
        codigo_ihq = exame["codigoInternoIhq"]
        if caso["status"] in STATUS_FORA_DA_FILA:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"O caso de origem {caso['numeroInterno']} está em status {caso['status']} "
                    "e não permite alterações na bancada de IHQ."
                ),
            )
        if exame_imutavel(exame["status"]):
            raise HTTPException(
                status_code=409,
                detail=(
                    f"O exame {codigo_ihq} está em status {exame['status']} "
                    "e não pode mais ser alterado diretamente na bancada."
                ),
            )
        if exame["status"] == "SOLICITADA":
            raise HTTPException(
                status_code=409,
                detail=f"Registre a chegada do exame {codigo_ihq} na bancada antes de operar rodadas.",
            )

    async def _validar_blocos(
        self, caso_numero: str, blocos_informados: list[str]
    ) -> list[str]:
        """Valida que todos os blocos existem e estão ativos no caso de origem (BLOCO/CELL_BLOCK)."""
        blocos_norm = list(
            dict.fromkeys(
                normalizar_codigo(codigo) for codigo in blocos_informados if str(codigo).strip()
            )
        )
        if not blocos_norm:
            raise HTTPException(
                status_code=422, detail="Selecione ao menos um bloco ativo do caso de origem."
            )
        blocos_ativos = (await self.ihq.listar_blocos_ativos_por_casos([caso_numero])).get(
            caso_numero, []
        )
        codigos_validos = {bloco["codigo"] for bloco in blocos_ativos}
        invalidos = [codigo for codigo in blocos_norm if codigo not in codigos_validos]
        if invalidos:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Bloco(s) inválido(s) ou indisponível(is) para o caso {caso_numero}: "
                    f"{', '.join(invalidos)}."
                ),
            )
        return blocos_norm

    async def _validar_anticorpos_ativos(self, anticorpo_ids: list[int]) -> list[int]:
        """Valida que todos os anticorpos existem no catálogo e estão ativos."""
        ids_unicos = list(dict.fromkeys(int(item) for item in anticorpo_ids))
        if not ids_unicos:
            raise HTTPException(
                status_code=422, detail="Selecione ao menos um anticorpo ativo do catálogo."
            )
        encontrados = await self.ihq.buscar_anticorpos_por_ids(ids_unicos)
        ativos_por_id = {item["id"]: item for item in encontrados if item["ativo"]}
        invalidos = [str(item_id) for item_id in ids_unicos if item_id not in ativos_por_id]
        if invalidos:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Todos os anticorpos selecionados devem existir e estar ativos no catálogo "
                    f"(IDs inválidos ou inativos: {', '.join(invalidos)})."
                ),
            )
        return ids_unicos

    async def _auditar_ihq(
        self,
        usuario: dict[str, Any],
        ip: str | None,
        acao: str,
        recurso: str,
        anterior: Any,
        novo: Any,
    ) -> None:
        """Persiste auditoria `NEGOCIO_CLINICO` na mesma transação com rollback atômico em falha."""
        responsavel = responsavel_autenticado(usuario)
        try:
            await registrar_auditoria(
                db=self.session,
                usuario=responsavel["login"],
                categoria="NEGOCIO_CLINICO",
                acao=acao,
                recurso=recurso,
                dados_anteriores=anterior,
                dados_novos=novo,
                ip_origem=ip,
            )
        except Exception:
            await self.session.rollback()
            raise

    async def obter_bancada(self, codigo: str) -> dict[str, Any]:
        """Retorna exame, resumo do caso, blocos disponíveis, catálogo ativo e rodadas."""
        exame, caso = await self._carregar_exame_e_caso(codigo)
        codigo_ihq = exame["codigoInternoIhq"]
        numero_caso = caso["numeroInterno"]

        blocos = (await self.ihq.listar_blocos_ativos_por_casos([numero_caso])).get(
            numero_caso, []
        )
        catalogo_anticorpos = await self.ihq.listar_anticorpos(somente_ativos=True)
        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(
            numero_caso, "IHQ", codigo_interno_ihq=codigo_ihq
        )
        editavel = (
            not exame_imutavel(exame["status"])
            and caso["status"] not in STATUS_FORA_DA_FILA
            and exame["status"] != "SOLICITADA"
        )
        return {
            "exame": exame,
            "caso": {
                "numeroInterno": caso["numeroInterno"],
                "tipoExame": caso["tipoExame"],
                "status": caso["status"],
                "etapaAtual": caso.get("etapaAtual"),
                "urgente": bool(caso.get("urgente")),
                "procedimento": caso.get("procedimento") or "",
                "quantidade": caso.get("quantidade") or 0,
                "dataEntradaSap": caso["dataEntradaSap"],
                "solicitacao": caso["solicitacao"],
            },
            "ocorrencia": ocorrencia,
            "editavel": editavel,
            "blocosDisponiveis": blocos,
            "catalogoAnticorpos": catalogo_anticorpos,
            "rodadas": exame.get("rodadas") or [],
        }

    async def criar_rodada(
        self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None
    ) -> dict[str, Any]:
        """Cria nova rodada interna `EM_EXECUCAO` validando blocos ativos e anticorpos ativos."""
        exame, caso = await self._carregar_exame_e_caso(entrada["codigoInternoIhq"])
        self._exigir_exame_editavel(exame, caso)
        codigo_ihq = exame["codigoInternoIhq"]
        numero_caso = caso["numeroInterno"]

        blocos = await self._validar_blocos(numero_caso, entrada.get("blocosSelecionados") or [])
        anticorpo_ids = await self._validar_anticorpos_ativos(entrada.get("anticorpoIds") or [])

        rodadas_atuais = await self.ihq.listar_rodadas(codigo_ihq)
        abertas = [r for r in rodadas_atuais if r["status"] in STATUS_RODADA_ABERTAS]
        if abertas:
            # IHQ-0018: as rodadas são sequenciais; a seguinte só começa após encerrar a anterior.
            numeros = ", ".join(str(r["numeroRodada"]) for r in abertas)
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Conclua a rodada {numeros} do exame {codigo_ihq} antes de iniciar outra rodada."
                ),
            )
        proximo_numero = max((r["numeroRodada"] for r in rodadas_atuais), default=0) + 1
        responsavel = responsavel_autenticado(usuario)
        agora = agora_iso()
        observacao = (
            str(entrada["observacao"]).strip() or None
            if entrada.get("observacao") is not None
            else None
        )

        rodada = await self.ihq.criar_rodada_interna(
            codigo_interno_ihq=codigo_ihq,
            numero_rodada=proximo_numero,
            blocos_selecionados=blocos,
            anticorpo_ids=anticorpo_ids,
            responsavel=responsavel,
            agora=agora,
            observacao=observacao,
        )
        todas_rodadas = await self.ihq.listar_rodadas(codigo_ihq)
        novo_status = derivar_status_exame(
            exame["status"], todas_rodadas, chegada_registrada=True
        )
        await self.ihq.sincronizar_resumo_exame(
            codigo_ihq,
            anticorpos=resumo_anticorpos_rodadas(todas_rodadas),
            novo_status=novo_status,
        )

        nomes_anticorpos = ", ".join(item["nome"] for item in rodada["anticorpos"])
        await self.casos.adicionar_historico(
            numero_caso,
            _evento_historico(
                responsavel,
                "IHQ_RODADA_CRIADA",
                f"Rodada {rodada['numeroRodada']} da IHQ {codigo_ihq} iniciada",
                f"Blocos: {', '.join(blocos)} · Anticorpos: {nomes_anticorpos}.",
                setor=SETOR_IHQ,
                ocorrido_em=agora,
            ),
        )
        await self._auditar_ihq(
            usuario,
            ip,
            "IHQ_RODADA_CRIADA",
            f"rodada_ihq:{rodada['id']}",
            None,
            rodada,
        )
        return {
            "rodada": await self.ihq.buscar_rodada(rodada["id"]) or rodada,
            "bancada": await self.obter_bancada(codigo_ihq),
        }

    async def atualizar_rodada(
        self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None
    ) -> dict[str, Any]:
        """Edita rodada interna `EM_EXECUCAO`, aplicando soft delete em anticorpos removidos."""
        exame, caso = await self._carregar_exame_e_caso(entrada["codigoInternoIhq"])
        self._exigir_exame_editavel(exame, caso)
        codigo_ihq = exame["codigoInternoIhq"]
        numero_caso = caso["numeroInterno"]

        rodada_id = int(entrada["rodadaId"])
        anterior = await self.ihq.buscar_rodada(rodada_id)
        if anterior is None or anterior["codigoInternoIhq"] != codigo_ihq:
            raise HTTPException(
                status_code=404,
                detail=f"Rodada {rodada_id} não encontrada para o exame {codigo_ihq}.",
            )
        if anterior["status"] != "EM_EXECUCAO":
            raise HTTPException(
                status_code=409,
                detail=(
                    f"A rodada {anterior['numeroRodada']} está em status {anterior['status']} "
                    "e permanece somente leitura."
                ),
            )
        if anterior["viaExecucao"] != "INTERNA":
            raise HTTPException(
                status_code=409,
                detail="Somente rodadas internas em execução podem ser editadas por esta operação.",
            )

        blocos_validos: list[str] | None = None
        if entrada.get("blocosSelecionados") is not None:
            blocos_validos = await self._validar_blocos(numero_caso, entrada["blocosSelecionados"])

        remover_ids = [int(item) for item in (entrada.get("removerAnticorpoIds") or [])]
        remover_set = set(remover_ids)
        anticorpos_entrada = entrada.get("anticorpos")
        if anticorpos_entrada is not None:
            vistos: set[int] = set()
            ids_finais: list[int] = []
            for item in anticorpos_entrada:
                aid = int(item["anticorpoId"])
                if aid in vistos:
                    raise HTTPException(
                        status_code=422,
                        detail=f"O anticorpo {aid} foi informado em duplicidade na rodada.",
                    )
                vistos.add(aid)
                if aid not in remover_set:
                    ids_finais.append(aid)
            if not ids_finais:
                raise HTTPException(
                    status_code=422,
                    detail="A rodada deve manter ao menos um anticorpo ativo.",
                )
            existentes_ids = {item["anticorpoId"] for item in anterior["anticorpos"]}
            novos_ids = [aid for aid in ids_finais if aid not in existentes_ids]
            if novos_ids:
                await self._validar_anticorpos_ativos(novos_ids)
        elif remover_set:
            restantes = [
                item["anticorpoId"]
                for item in anterior["anticorpos"]
                if item["anticorpoId"] not in remover_set
            ]
            if not restantes:
                raise HTTPException(
                    status_code=422,
                    detail="A rodada deve manter ao menos um anticorpo ativo.",
                )

        atualizar_obs = "observacao" in entrada
        observacao = (
            (str(entrada["observacao"]).strip() or None)
            if atualizar_obs and entrada["observacao"] is not None
            else None
        )
        agora = agora_iso()
        atualizada = await self.ihq.atualizar_rodada_interna(
            rodada_id=rodada_id,
            blocos_selecionados=blocos_validos,
            observacao=observacao,
            atualizar_observacao=atualizar_obs,
            anticorpos=anticorpos_entrada,
            remover_anticorpo_ids=remover_ids,
            agora=agora,
        )
        if atualizada is None:
            raise HTTPException(
                status_code=409,
                detail=f"A rodada {anterior['numeroRodada']} não está mais em execução.",
            )

        todas_rodadas = await self.ihq.listar_rodadas(codigo_ihq)
        await self.ihq.sincronizar_resumo_exame(
            codigo_ihq,
            anticorpos=resumo_anticorpos_rodadas(todas_rodadas),
        )
        await self._auditar_ihq(
            usuario,
            ip,
            "IHQ_RODADA_ATUALIZADA",
            f"rodada_ihq:{rodada_id}",
            anterior,
            atualizada,
        )
        return {
            "rodada": await self.ihq.buscar_rodada(rodada_id) or atualizada,
            "bancada": await self.obter_bancada(codigo_ihq),
        }

    async def concluir_rodada(
        self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None
    ) -> dict[str, Any]:
        """Fecha rodada interna exigindo >=1 EXECUTADO e nenhum SOLICITADO/PENDENTE."""
        exame, caso = await self._carregar_exame_e_caso(entrada["codigoInternoIhq"])
        self._exigir_exame_editavel(exame, caso)
        codigo_ihq = exame["codigoInternoIhq"]
        numero_caso = caso["numeroInterno"]

        rodada_id = int(entrada["rodadaId"])
        anterior = await self.ihq.buscar_rodada(rodada_id)
        if anterior is None or anterior["codigoInternoIhq"] != codigo_ihq:
            raise HTTPException(
                status_code=404,
                detail=f"Rodada {rodada_id} não encontrada para o exame {codigo_ihq}.",
            )
        if anterior["status"] != "EM_EXECUCAO":
            raise HTTPException(
                status_code=409,
                detail=(
                    f"A rodada {anterior['numeroRodada']} está em status {anterior['status']} "
                    "e não pode ser concluída."
                ),
            )

        anticorpos = anterior["anticorpos"]
        pendentes = [
            item["nome"]
            for item in anticorpos
            if item["status"] in STATUS_ANTICORPO_PENDENTES_CONCLUSAO
        ]
        if pendentes:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Existem anticorpos pendentes na rodada {anterior['numeroRodada']}: "
                    f"{', '.join(pendentes)}."
                ),
            )
        executados = [item for item in anticorpos if item["status"] == "EXECUTADO"]
        if not executados:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"A rodada {anterior['numeroRodada']} exige ao menos um anticorpo "
                    "com status EXECUTADO para ser concluída."
                ),
            )

        agora = agora_iso()
        responsavel = responsavel_autenticado(usuario)
        atualizar_obs = "observacao" in entrada
        observacao = (
            (str(entrada["observacao"]).strip() or None)
            if atualizar_obs and entrada["observacao"] is not None
            else None
        )

        concluida = await self.ihq.concluir_rodada(
            rodada_id=rodada_id,
            agora=agora,
            observacao=observacao,
            atualizar_observacao=atualizar_obs,
        )
        if concluida is None:
            raise HTTPException(
                status_code=409,
                detail=f"A rodada {anterior['numeroRodada']} já foi encerrada.",
            )

        todas_rodadas = await self.ihq.listar_rodadas(codigo_ihq)
        novo_status = derivar_status_exame(
            exame["status"], todas_rodadas, chegada_registrada=True
        )
        await self.ihq.sincronizar_resumo_exame(
            codigo_ihq,
            anticorpos=resumo_anticorpos_rodadas(todas_rodadas),
            novo_status=novo_status,
        )

        await self.casos.adicionar_historico(
            numero_caso,
            _evento_historico(
                responsavel,
                "IHQ_RODADA_CONCLUIDA",
                f"Rodada {concluida['numeroRodada']} da IHQ {codigo_ihq} concluída",
                f"Anticorpos executados: {', '.join(item['nome'] for item in executados)}.",
                setor=SETOR_IHQ,
                ocorrido_em=agora,
            ),
        )
        await self._auditar_ihq(
            usuario,
            ip,
            "IHQ_RODADA_CONCLUIDA",
            f"rodada_ihq:{rodada_id}",
            anterior,
            concluida,
        )
        return {
            "rodada": await self.ihq.buscar_rodada(rodada_id) or concluida,
            "bancada": await self.obter_bancada(codigo_ihq),
        }

    async def concluir_exame(
        self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None
    ) -> dict[str, Any]:
        """Conclui tecnicamente a IHQ -> RETORNADA_MICROSCOPIA sem alterar `ApCaso.status`."""
        exame, caso = await self._carregar_exame_e_caso(entrada["codigoInternoIhq"])
        self._exigir_exame_editavel(exame, caso)
        codigo_ihq = exame["codigoInternoIhq"]
        numero_caso = caso["numeroInterno"]

        rodadas = await self.ihq.listar_rodadas(codigo_ihq)
        abertas = [r for r in rodadas if r["status"] in STATUS_RODADA_ABERTAS]
        if abertas:
            numeros = ", ".join(str(r["numeroRodada"]) for r in abertas)
            raise HTTPException(
                status_code=422,
                detail=(
                    "Conclua ou encerre as rodadas em aberto antes de concluir tecnicamente "
                    f"a IHQ (rodada(s): {numeros})."
                ),
            )
        concluidas = [r for r in rodadas if r["status"] == "CONCLUIDA"]
        if not concluidas:
            raise HTTPException(
                status_code=422,
                detail="É necessário concluir ao menos uma rodada antes de encerrar tecnicamente a IHQ.",
            )

        agora = agora_iso()
        responsavel = responsavel_autenticado(usuario)
        status_anterior = exame["status"]
        obs_informada = entrada.get("observacaoTecnica")
        obs_tecnica = (
            str(obs_informada).strip() or None
            if obs_informada is not None
            else exame.get("observacaoTecnica")
        )

        await self.ihq.sincronizar_resumo_exame(
            codigo_ihq, anticorpos=resumo_anticorpos_rodadas(rodadas)
        )
        exame_concluido = await self.ihq.atualizar_status_exame(
            codigo_ihq,
            "RETORNADA_MICROSCOPIA",
            status_esperado=status_anterior,
            concluida_tecnicamente_em=agora,
            observacao_tecnica=obs_tecnica,
            atualizar_conclusao=True,
        )
        if exame_concluido is None:
            raise HTTPException(
                status_code=409,
                detail=f"O exame {codigo_ihq} foi alterado concorrentemente e não pôde ser concluído.",
            )

        ocorrencia_anterior = await self.etapas.buscar_ocorrencia_ativa(
            numero_caso, "IHQ", codigo_interno_ihq=codigo_ihq
        )
        ocorrencia_fechada = ocorrencia_anterior
        if ocorrencia_anterior is not None:
            if ocorrencia_anterior["status"] == "PENDENTE":
                iniciada = await self.etapas.iniciar_ocorrencia(
                    ocorrencia_anterior["id"], responsavel, agora
                )
                ocorrencia_fechada = iniciada or ocorrencia_anterior
            fechada = await self.etapas.concluir_ocorrencia(
                ocorrencia_fechada["id"], responsavel, agora
            )
            ocorrencia_fechada = fechada or ocorrencia_fechada

        # Preserva `ApCaso.status` e `etapaAtual` (independência do HP).
        await self.casos.adicionar_historico(
            numero_caso,
            _evento_historico(
                responsavel,
                "IHQ_CONCLUIDA",
                f"IHQ {codigo_ihq} concluída tecnicamente",
                obs_tecnica
                or f"{len(concluidas)} rodada(s) concluída(s); retornada à Microscopia.",
                setor=SETOR_IHQ,
                ocorrido_em=agora,
            ),
        )
        await self._auditar_ihq(
            usuario,
            ip,
            "IHQ_CONCLUIDA",
            f"exame_ihq:{codigo_ihq}",
            {
                "status": status_anterior,
                "observacaoTecnica": exame.get("observacaoTecnica"),
                "ocorrencia": ocorrencia_anterior,
            },
            {
                "status": "RETORNADA_MICROSCOPIA",
                "concluidaTecnicamenteEm": agora,
                "observacaoTecnica": obs_tecnica,
                "ocorrencia": ocorrencia_fechada,
            },
        )
        return {
            "exame": await self.ihq.buscar_exame(codigo_ihq) or exame_concluido,
            "ocorrencia": ocorrencia_fechada,
            "bancada": await self.obter_bancada(codigo_ihq),
        }
