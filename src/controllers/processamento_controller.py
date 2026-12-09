"""Regras de negócio do Processamento técnico: fila, chegada, lâminas por cassete e conclusão."""

from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.clivagem_helper import ordem_rotulo
from ..helpers.fluxo_helper import STATUS_CASO_POR_ETAPA, proxima_etapa
from ..helpers.processamento_helper import (
    COLORACOES_LAMINA,
    NOMES_COLORACOES_LAMINA,
    coloracoes_sugeridas,
    registro_etapa_processamento,
    rotulo_lamina,
)
from ..providers.interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface
from ..providers.interfaces.macroscopia_provider_interface import MacroscopiaProviderInterface
from ..providers.interfaces.processamento_provider_interface import ProcessamentoProviderInterface
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface
from .etapa_setor_controller import EtapaSetorController
from .macroscopia_controller import amostras_do_caso
from .reception_controller import (
    ETAPAS,
    STATUS_CASO_BLOQUEADOS,
    _auditar,
    _evento_historico,
    agora_iso,
    responsavel_autenticado,
)


ETAPA = "PROCESSAMENTO"
SETOR_PROCESSAMENTO = "Processamento"


class ProcessamentoController(EtapaSetorController):
    """Gera as lâminas dos cassetes da macro e encaminha o caso à Microscopia."""

    ETAPA = ETAPA
    SETOR = SETOR_PROCESSAMENTO
    NO_SETOR = "no Processamento"
    # Citopatológico (centrifugação, cell-block) fica fora deste change (add-technical-processing).
    TIPOS_EXAME = frozenset({"HP"})

    def __init__(
        self,
        casos: ReceptionProviderInterface,
        etapas: CasoEtapaProviderInterface,
        session: AsyncSession,
        laminas: ProcessamentoProviderInterface | None = None,
        macroscopia: MacroscopiaProviderInterface | None = None,
    ):
        super().__init__(casos, etapas, session)
        self._laminas = laminas
        self._macroscopia = macroscopia

    @property
    def laminas(self) -> ProcessamentoProviderInterface:
        if self._laminas is None:
            raise RuntimeError("ProcessamentoController sem provider de lâminas.")
        return self._laminas

    @property
    def macroscopia(self) -> MacroscopiaProviderInterface:
        if self._macroscopia is None:
            raise RuntimeError("ProcessamentoController sem provider da macroscopia.")
        return self._macroscopia

    async def _cassetes(self, numero: str) -> list[dict[str, Any]]:
        cassetes = await self.macroscopia.listar_cassetes(numero)
        return sorted(cassetes, key=lambda item: ordem_rotulo(item["rotulo"]))

    async def _laminas_ordenadas(self, numero: str, cassetes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Lâminas ativas na ordem dos cassetes e, dentro do cassete, na ordem de criação."""
        posicao = {item["codigo"]: indice for indice, item in enumerate(cassetes)}
        laminas = await self.laminas.listar_laminas(numero)
        return sorted(laminas, key=lambda item: (posicao.get(item["codigoCassete"], len(posicao)), item.get("sequencia", 0)))

    async def obter_bancada(self, numero: str) -> dict[str, Any]:
        """Caso, dados da macro, cassetes, lâminas e se a bancada aceita alteração."""
        caso = await self._caso_existente(numero)
        numero = caso["numeroInterno"]
        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(numero, ETAPA)
        macro = await self.macroscopia.buscar_ultimo_concluido(numero)
        cassetes = await self._cassetes(numero)
        concluidas = [item for item in await self.etapas.listar_etapas(numero) if item["etapa"] == ETAPA and item["status"] == "CONCLUIDA"]
        editavel = (
            ocorrencia is not None
            and ocorrencia["status"] == "EM_ANDAMENTO"
            and caso["status"] not in STATUS_CASO_BLOQUEADOS
            and self._atende(caso["tipoExame"])
        )
        return {
            "caso": {chave: caso.get(chave) for chave in (
                "numeroInterno", "tipoExame", "status", "etapaAtual", "urgente", "procedimento",
                "quantidade", "dataEntradaSap", "solicitacao",
            )},
            "amostras": amostras_do_caso(caso),
            "ocorrencia": ocorrencia,
            "ultimaConclusao": concluidas[-1] if concluidas else None,
            "editavel": editavel,
            "macroscopia": {
                chave: macro.get(chave)
                for chave in ("tipoMaterial", "rotaProcessamento", "sobraEmFixador", "responsavel", "registradoEm")
            } if macro else None,
            "cassetes": cassetes,
            "laminas": await self._laminas_ordenadas(numero, cassetes),
            "catalogoColoracoes": COLORACOES_LAMINA,
        }

    async def _ocorrencia_editavel(self, caso: dict[str, Any]) -> dict[str, Any]:
        """Lâminas só mudam depois de assumir o caso e antes de concluir o Processamento."""
        numero = caso["numeroInterno"]
        if caso["status"] in STATUS_CASO_BLOQUEADOS:
            rotulo = STATUS_CASO_BLOQUEADOS[caso["status"]]
            raise HTTPException(status_code=409, detail=f'O caso {numero} está "{rotulo}" e não aceita registro no Processamento.')
        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(numero, ETAPA)
        if ocorrencia is None:
            etapas = await self.etapas.listar_etapas(numero)
            if any(item["etapa"] == ETAPA and item["status"] == "CONCLUIDA" for item in etapas):
                raise HTTPException(status_code=409, detail=f"O processamento do caso {numero} já foi concluído e não pode ser alterado.")
            raise HTTPException(status_code=409, detail=f"O caso {numero} não está no Processamento.")
        if not self._atende(caso["tipoExame"]):
            raise HTTPException(status_code=409, detail=f"Exames {caso['tipoExame']} ainda não são atendidos no Processamento neste sistema.")
        if ocorrencia["status"] != "EM_ANDAMENTO":
            raise HTTPException(status_code=409, detail=f"Assuma o caso {numero} na bancada antes de registrar o processamento.")
        return ocorrencia

    async def _nova_lamina(
        self, numero: str, cassete: dict[str, Any], coloracao: str, ocorrencia: dict[str, Any],
        responsavel: dict[str, str], agora: str, todas: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Cria a lâmina sob o cassete; a sequência no cassete nunca é reaproveitada."""
        sequencia = 1 + sum(1 for item in todas if item["codigoCassete"] == cassete["codigo"])
        criada = await self.laminas.criar_lamina(numero, await self.laminas.proximo_codigo_lamina(numero), cassete["codigo"], {
            "tipoItem": "LAMINA",
            "rotulo": rotulo_lamina(cassete["rotulo"], sequencia),
            "rotuloCassete": cassete["rotulo"],
            "sequencia": sequencia,
            "coloracao": coloracao,
            "origem": "ROTINA",
            "status": "DISPONIVEL",
            "ocorrenciaProcessamentoId": ocorrencia["id"],
            "criadoPor": responsavel,
            "criadoEm": agora,
        })
        todas.append(criada)
        return criada

    async def _resposta_laminas(self, numero: str, **extra: Any) -> dict[str, Any]:
        cassetes = await self._cassetes(numero)
        return {"laminas": await self._laminas_ordenadas(numero, cassetes), **extra}

    async def gerar_sugeridas(self, numero: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Para cada cassete ainda sem lâmina: uma H&E e uma por coloração especial da macro."""
        return await self._com_codigo_unico(lambda: self._gerar_sugeridas(numero, usuario, ip))

    async def _gerar_sugeridas(self, numero: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        caso = await self._caso_existente(numero)
        numero = caso["numeroInterno"]
        ocorrencia = await self._ocorrencia_editavel(caso)
        cassetes = await self._cassetes(numero)
        todas = await self.laminas.listar_laminas(numero, incluir_removidas=True)
        com_lamina = {item["codigoCassete"] for item in todas if not item.get("removidoEm")}
        responsavel, agora = responsavel_autenticado(usuario), agora_iso()
        criadas = [
            await self._nova_lamina(numero, cassete, coloracao, ocorrencia, responsavel, agora, todas)
            for cassete in cassetes if cassete["codigo"] not in com_lamina
            for coloracao in coloracoes_sugeridas(cassete)
        ]
        if criadas:
            await _auditar(self.session, usuario, ip, "PROCESSAMENTO_LAMINAS_SUGERIDAS", f"caso_ap:{numero}", None, {"laminas": criadas})
        return await self._resposta_laminas(numero, criadas=len(criadas))

    async def criar_lamina(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Lâmina avulsa (nova lâmina ou coloração a mais) sob um cassete do caso."""
        return await self._com_codigo_unico(lambda: self._criar_lamina(entrada, usuario, ip))

    async def _criar_lamina(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        caso = await self._caso_existente(entrada["numeroInterno"])
        numero = caso["numeroInterno"]
        ocorrencia = await self._ocorrencia_editavel(caso)
        codigo_cassete = entrada["codigoCassete"].strip().upper()
        cassete = next((item for item in await self._cassetes(numero) if item["codigo"] == codigo_cassete), None)
        if cassete is None:
            raise HTTPException(status_code=422, detail=f"O cassete {codigo_cassete} não pertence a este caso.")
        coloracao = entrada["coloracao"].strip().upper()
        if coloracao not in NOMES_COLORACOES_LAMINA:
            raise HTTPException(status_code=422, detail=f"A coloração {entrada['coloracao']} não está no catálogo.")
        todas = await self.laminas.listar_laminas(numero, incluir_removidas=True)
        criada = await self._nova_lamina(numero, cassete, coloracao, ocorrencia, responsavel_autenticado(usuario), agora_iso(), todas)
        await _auditar(self.session, usuario, ip, "PROCESSAMENTO_LAMINA_CRIADA", f"item_material:{criada['codigo']}", None, criada)
        return await self._resposta_laminas(numero)

    async def remover_lamina(self, numero: str, codigo: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Remoção lógica antes da conclusão (sem DELETE físico, 06-arquitetura.md)."""
        caso = await self._caso_existente(numero)
        numero = caso["numeroInterno"]
        ocorrencia = await self._ocorrencia_editavel(caso)
        anterior = next((item for item in await self.laminas.listar_laminas(numero) if item["codigo"] == codigo.strip().upper()), None)
        if anterior is None:
            raise HTTPException(status_code=404, detail=f"Lâmina {codigo} não encontrada no caso {numero}.")
        if anterior.get("ocorrenciaProcessamentoId") != ocorrencia["id"]:
            raise HTTPException(status_code=409, detail=f"A lâmina {anterior['rotulo']} é de um processamento já concluído e não pode ser removida.")
        dados = {chave: valor for chave, valor in anterior.items() if chave not in ("codigo", "codigoCassete")}
        dados.update({"removidoPor": responsavel_autenticado(usuario), "removidoEm": agora_iso()})
        gravado = await self.laminas.atualizar_lamina(anterior["codigo"], dados)
        await _auditar(self.session, usuario, ip, "PROCESSAMENTO_LAMINA_REMOVIDA", f"item_material:{anterior['codigo']}", anterior, gravado)
        return await self._resposta_laminas(numero)

    async def concluir(self, numero: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Exige lâmina em todo cassete, fecha o Processamento e abre a Microscopia na mesma transação."""
        caso = await self._caso_existente(numero)
        numero = caso["numeroInterno"]
        ocorrencia = await self._ocorrencia_editavel(caso)
        cassetes = await self._cassetes(numero)
        laminas = await self._laminas_ordenadas(numero, cassetes)
        if not cassetes:
            raise HTTPException(status_code=422, detail="O caso não tem cassetes registrados na Macroscopia; não há lâminas a gerar.")
        pendencias = [
            f"Gere ao menos uma lâmina do cassete {cassete['rotulo']}."
            for cassete in cassetes
            if not any(item["codigoCassete"] == cassete["codigo"] for item in laminas)
        ]
        if pendencias:
            raise HTTPException(status_code=422, detail=" ".join(pendencias))
        destino = proxima_etapa(caso["tipoExame"], ETAPA)
        if destino is None:
            raise HTTPException(status_code=409, detail=f"O fluxo do exame {caso['tipoExame']} não passa pelo Processamento.")

        agora = agora_iso()
        responsavel = responsavel_autenticado(usuario)
        if await self.etapas.concluir_ocorrencia(ocorrencia["id"], responsavel, agora) is None:
            raise HTTPException(status_code=409, detail=f"O processamento do caso {numero} já foi concluído por outro usuário.")
        proxima = await self.etapas.abrir_ocorrencia(numero, destino)
        macro = await self.macroscopia.buscar_ultimo_concluido(numero)
        registro = registro_etapa_processamento(
            cassetes, laminas, (macro or {}).get("rotaProcessamento"), responsavel, agora,
        )

        status_anterior, etapa_anterior = caso["status"], caso.get("etapaAtual")
        caso.update({
            "status": STATUS_CASO_POR_ETAPA[destino],
            "etapaAtual": destino,
            "etapaAtualDesde": agora,
            "registros": [*(caso.get("registros") or []), registro],
        })
        await self.casos.salvar_caso(caso)
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "PROCESSAMENTO_CONCLUIDO", "Processamento concluído",
            f"{len(laminas)} lâmina{'s' if len(laminas) != 1 else ''} de {len(cassetes)} cassete{'s' if len(cassetes) != 1 else ''}. "
            f"Encaminhado para {ETAPAS[destino]}.",
            setor=SETOR_PROCESSAMENTO, ocorrido_em=agora,
        ))
        await _auditar(
            self.session, usuario, ip, "PROCESSAMENTO_CONCLUIDO", f"caso_ap:{numero}",
            {"status": status_anterior, "etapaAtual": etapa_anterior},
            {"status": caso["status"], "etapaAtual": destino, "laminas": laminas, "proximaOcorrencia": proxima},
        )
        return await self.obter_bancada(numero)
