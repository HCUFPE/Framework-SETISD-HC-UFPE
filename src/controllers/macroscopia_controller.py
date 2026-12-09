"""Regras de negócio da bancada de Macroscopia: fila, chegada, registro, clivagem e conclusão."""

from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.clivagem_helper import (
    CATALOGO_COLORACOES,
    COLORACAO_IMPLICITA,
    JUSTIFICATIVAS_SEM_CASSETE,
    NOMES_COLORACOES,
    ROTULO_CASSETE,
    base_do_rotulo,
    normalizar_rotulo,
    ordem_rotulo,
    proximo_rotulo,
)
from ..helpers.caso_etapa_helper import observacao_retorno
from ..helpers.fluxo_helper import STATUS_CASO_POR_ETAPA, proxima_etapa
from ..helpers.laudo_macroscopia_helper import rotulo_amostra, texto_consolidado
from ..helpers.mascara_helper import tem_lacuna_pendente
from ..providers.interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface
from ..providers.interfaces.macroscopia_provider_interface import MacroscopiaProviderInterface
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface
from .etapa_setor_controller import STATUS_FORA_DA_FILA, EtapaSetorController, SituacaoFila
from .reception_controller import (
    ETAPAS,
    STATUS_CASO_BLOQUEADOS,
    TIPOS_NAO_CONFORMIDADE,
    _auditar,
    _evento_historico,
    agora_iso,
    responsavel_autenticado,
)


ETAPA = "MACROSCOPIA"
SETOR_MACROSCOPIA = "Macroscopia"
__all__ = ["MacroscopiaController", "STATUS_FORA_DA_FILA", "SituacaoFila", "amostras_do_caso"]
# Motivos da lista padronizada que fazem sentido na bancada (11/11 e 04/12). Os motivos
# próprios da bancada (peça faltante, peças invertidas…) aguardam validação do SAP (M1).
MOTIVOS_NC_BANCADA = (
    "QUANTIDADE_FRASCOS_DIVERGENTE",
    "NUMERACAO_FRASCOS_DIVERGENTE",
    "PECAS_NAO_DESCRITAS",
    "EXAME_NAO_CORRESPONDE_MATERIAL",
    "LATERALIDADE_DIVERGENTE",
    "FALTA_DESCRICAO_FRASCO",
    "IDENTIFICACAO_ILEGIVEL",
    "ACONDICIONAMENTO_INADEQUADO",
    "OUTROS",
)


def amostras_do_caso(caso: dict[str, Any]) -> list[dict[str, str]]:
    """Amostras-raiz do caso (`ApItemMaterial`), com número e descrição do material vindos do AGHU.

    A descrição macroscópica é indexada pelo `codigo` do item da amostra, o mesmo que será
    pai dos cassetes. Itens antigos sem `numeroAmostraAghu` usam a amostra AGHU de mesma posição.
    """
    numero_interno = caso["numeroInterno"]
    amostras_aghu = (caso.get("solicitacao") or {}).get("amostras") or []
    raizes = [item for item in caso.get("materiais") or [] if item.get("tipoItem", "AMOSTRA") == "AMOSTRA"]
    if not raizes:  # caso sem itens: mesma regra de código da confirmação de entrada
        raizes = [
            {"codigo": numero_interno if indice == 0 else f"{numero_interno}-F{indice + 1}"}
            for indice in range(len(amostras_aghu))
        ]
    amostras = []
    for indice, item in enumerate(raizes):
        posicional = amostras_aghu[indice] if indice < len(amostras_aghu) else {}
        numero = str(item.get("numeroAmostraAghu") or posicional.get("numeroAmostra") or indice + 1)
        aghu = next((a for a in amostras_aghu if str(a.get("numeroAmostra")) == numero), posicional)
        amostras.append({
            "codigoAmostra": item["codigo"],
            "numeroAmostra": numero,
            "descricaoMaterial": aghu.get("descricaoMaterial") or item.get("descricao") or "",
        })
    return amostras


def _pendencias_conclusao(dados: dict[str, Any]) -> list[str]:
    """Campos obrigatórios da conclusão (HC5 RNF007), em mensagens para a interface."""
    pendencias = [
        f"Descreva a a{rotulo_amostra(item)[1:]}."  # "Descreva a amostra 2 (DESCRIÇÃO DO AGHU)."
        for item in dados["descricoesAmostras"]
        if not item["texto"].strip()
    ]
    for item in dados["descricoesAmostras"]:
        cassetes = item.get("cassetes") or []
        if not cassetes and not item.get("justificativaSemCassete"):
            pendencias.append(f"Registre ao menos um cassete da a{rotulo_amostra(item)[1:]} ou justifique a ausência.")
        pendencias.extend(
            f"Informe os fragmentos do cassete {cassete['rotulo']}."
            for cassete in cassetes
            if not cassete.get("fragmentosVarios") and not cassete.get("quantidadeFragmentos")
        )
    pendencias.extend(
        f"Preencha as lacunas da máscara na a{rotulo_amostra(item)[1:]}."
        for item in dados["descricoesAmostras"]
        if tem_lacuna_pendente(item["texto"])
    )
    if not (dados.get("tipoMaterial") or "").strip():
        pendencias.insert(0, "Informe o tipo de material.")
    if dados.get("sobraEmFixador") is None:
        pendencias.append("Informe se há sobra em fixador.")
    if not dados.get("rotaProcessamento"):
        pendencias.append("Informe a rota de processamento.")
    return pendencias


def _laudo_vigente(versoes: list[dict[str, Any]]) -> dict[str, Any] | None:
    """A vigente é a única versão não substituída."""
    return next((item for item in reversed(versoes) if item["status"] == "CONCLUIDO"), None)


class MacroscopiaController(EtapaSetorController):
    """Orquestra Recepção (agregado do caso), `caso_etapa` e registros da macroscopia na mesma sessão."""

    ETAPA = ETAPA
    SETOR = SETOR_MACROSCOPIA
    NO_SETOR = "na Macroscopia"

    def __init__(
        self,
        casos: ReceptionProviderInterface,
        etapas: CasoEtapaProviderInterface,
        session: AsyncSession,
        registros: MacroscopiaProviderInterface | None = None,
    ):
        super().__init__(casos, etapas, session)
        self.registros = registros

    # --- Registro da macroscopia (change add-macroscopy-record) -----------------------------

    def _exigir_registros(self) -> MacroscopiaProviderInterface:
        """O provider de registros só é necessário nas operações do registro."""
        if self.registros is None:
            raise RuntimeError("MacroscopiaController sem provider de registros.")
        return self.registros

    async def obter_registro(self, numero: str) -> dict[str, Any]:
        """Dados da bancada: caso, amostras, ocorrência ativa e registro (rascunho ou último concluído)."""
        registros = self._exigir_registros()
        caso = await self._caso_existente(numero)
        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(caso["numeroInterno"], ETAPA)
        registro = await registros.buscar_por_ocorrencia(ocorrencia["id"]) if ocorrencia else None
        if registro is None and ocorrencia is None:
            registro = await registros.buscar_ultimo_concluido(caso["numeroInterno"])
        amostras = amostras_do_caso(caso)
        editavel = (
            ocorrencia is not None
            and ocorrencia["status"] == "EM_ANDAMENTO"
            and caso["status"] not in STATUS_CASO_BLOQUEADOS
            and (registro is None or registro["situacao"] == "RASCUNHO")
        )
        return {
            "caso": {chave: caso.get(chave) for chave in (
                "numeroInterno", "tipoExame", "status", "etapaAtual", "urgente", "procedimento",
                "quantidade", "dataEntradaSap", "solicitacao",
            )},
            "amostras": amostras,
            "ocorrencia": ocorrencia,
            "registro": registro,
            "editavel": editavel,
            "cassetes": await self._cassetes(caso["numeroInterno"]),
            # Copiar e imprimir usam a versão vigente do laudo (add-macroscopy-report).
            "laudos": await registros.listar_laudos(caso["numeroInterno"]),
            "catalogoColoracoes": CATALOGO_COLORACOES,
            "justificativasSemCassete": [
                {"codigo": codigo, "rotulo": rotulo.capitalize()} for codigo, rotulo in JUSTIFICATIVAS_SEM_CASSETE.items()
            ],
        }

    def _dados_registro(self, entrada: dict[str, Any], amostras: list[dict[str, str]]) -> dict[str, Any]:
        """Normaliza o formulário: uma descrição por amostra do caso, na ordem do recebimento."""
        recebidas = {amostra["codigoAmostra"] for amostra in amostras}
        textos: dict[str, str] = {}
        justificativas: dict[str, str | None] = {}
        mascaras: dict[str, int | None] = {}
        for item in entrada.get("descricoesAmostras", []):
            codigo = str(item["codigoAmostra"]).strip().upper()
            if codigo not in recebidas:
                raise HTTPException(status_code=422, detail=f"A amostra {codigo} não pertence a este caso.")
            textos[codigo] = item.get("texto") or ""
            justificativas[codigo] = item.get("justificativaSemCassete")
            mascaras[codigo] = item.get("mascaraTextoId")
        return {
            "tipoMaterial": (entrada.get("tipoMaterial") or "").strip() or None,
            "descricoesAmostras": [
                {
                    **amostra,
                    "texto": textos.get(amostra["codigoAmostra"], ""),
                    "justificativaSemCassete": justificativas.get(amostra["codigoAmostra"]),
                    "mascaraTextoId": mascaras.get(amostra["codigoAmostra"]),
                }
                for amostra in amostras
            ],
            "sobraEmFixador": entrada.get("sobraEmFixador"),
            "pesoGramas": entrada.get("pesoGramas"),
            "medidas": (entrada.get("medidas") or "").strip() or None,
            "rotaProcessamento": entrada.get("rotaProcessamento"),
        }

    async def _ocorrencia_editavel(self, caso: dict[str, Any]) -> dict[str, Any]:
        """Só se registra na ocorrência EM_ANDAMENTO, isto é, depois de assumir o caso na bancada."""
        numero = caso["numeroInterno"]
        if caso["status"] in STATUS_CASO_BLOQUEADOS:
            rotulo = STATUS_CASO_BLOQUEADOS[caso["status"]]
            raise HTTPException(status_code=409, detail=f'O caso {numero} está "{rotulo}" e não aceita registro de macroscopia.')
        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(numero, ETAPA)
        if ocorrencia is None:
            if await self._exigir_registros().buscar_ultimo_concluido(numero):
                raise HTTPException(status_code=409, detail=f"A macroscopia do caso {numero} já foi concluída e não pode ser alterada.")
            raise HTTPException(status_code=409, detail=f"O caso {numero} não está na Macroscopia.")
        if ocorrencia["status"] != "EM_ANDAMENTO":
            raise HTTPException(status_code=409, detail=f"Assuma o caso {numero} na bancada antes de registrar a macroscopia.")
        return ocorrencia

    async def _gravar(
        self, caso: dict[str, Any], ocorrencia: dict[str, Any], versao: int, dados: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """Cria (versão 0) ou atualiza com controle otimista; devolve (anterior, gravado)."""
        registros = self._exigir_registros()
        anterior = await registros.buscar_por_ocorrencia(ocorrencia["id"])
        if anterior is None:
            if versao != 0:
                raise HTTPException(status_code=409, detail="O registro informado não existe mais. Recarregue a página.")
            return None, await registros.criar(caso["numeroInterno"], ocorrencia["id"], dados)
        if anterior["situacao"] != "RASCUNHO":
            raise HTTPException(status_code=409, detail=f"A macroscopia do caso {caso['numeroInterno']} já foi concluída e não pode ser alterada.")
        gravado = await registros.atualizar(anterior["id"], versao, dados)
        if gravado is None:
            responsavel = anterior["responsavel"].get("nome", "outro usuário")
            raise HTTPException(
                status_code=409,
                detail=f"O registro foi alterado por {responsavel} (versão {anterior['versao']}). Recarregue para ver as alterações antes de salvar.",
            )
        return anterior, gravado

    async def salvar_rascunho(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Grava o rascunho sem exigir completude (RF005); qualquer perfil autorizado retoma."""
        caso = await self._caso_existente(entrada["numeroInterno"])
        ocorrencia = await self._ocorrencia_editavel(caso)
        agora = agora_iso()
        dados = {
            **self._dados_registro(entrada, amostras_do_caso(caso)),
            "situacao": "RASCUNHO",
            "responsavel": responsavel_autenticado(usuario),
            "atualizadoEm": agora,
        }
        anterior, gravado = await self._gravar(caso, ocorrencia, entrada["versao"], dados)
        await _auditar(self.session, usuario, ip, "MACROSCOPIA_RASCUNHO", f"caso_ap:{caso['numeroInterno']}", anterior, gravado)
        return gravado

    async def concluir(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Valida, grava o laudo, fecha a Macroscopia e abre a próxima etapa na mesma transação."""
        caso = await self._caso_existente(entrada["numeroInterno"])
        numero = caso["numeroInterno"]
        ocorrencia = await self._ocorrencia_editavel(caso)
        dados = self._dados_registro(entrada, amostras_do_caso(caso))
        cassetes = [item for item in await self._cassetes(numero) if item["ocorrenciaMacroscopiaId"] == ocorrencia["id"]]
        for amostra in dados["descricoesAmostras"]:
            # Retrato dos cassetes no registro concluído (imutáveis depois da conclusão).
            amostra["cassetes"] = [
                {chave: item.get(chave) for chave in (
                    "codigo", "rotulo", "quantidadeFragmentos", "fragmentosVarios", "descricao", "coloracoesEspeciais",
                )}
                for item in cassetes if item["codigoAmostra"] == amostra["codigoAmostra"]
            ]
            if amostra["cassetes"]:
                amostra["justificativaSemCassete"] = None
        pendencias = _pendencias_conclusao(dados)
        if pendencias:
            raise HTTPException(status_code=422, detail=" ".join(pendencias))
        destino = proxima_etapa(caso["tipoExame"], ETAPA)
        if destino is None:
            raise HTTPException(status_code=409, detail=f"O fluxo do exame {caso['tipoExame']} não passa pela Macroscopia.")

        agora = agora_iso()
        responsavel = responsavel_autenticado(usuario)
        laudo = (entrada.get("textoLaudo") or "").strip() or texto_consolidado(numero, dados["descricoesAmostras"])
        if tem_lacuna_pendente(laudo):
            raise HTTPException(status_code=422, detail="Preencha as lacunas da máscara no texto do laudo.")
        dados.update({
            "situacao": "CONCLUIDO",
            "descricaoMacroscopica": laudo,
            "responsavel": responsavel,
            "atualizadoEm": agora,
            "registradoEm": agora,
        })
        anterior, gravado = await self._gravar(caso, ocorrencia, entrada["versao"], dados)
        laudo = await self._registrar_laudo(numero, {
            "casoEtapaId": ocorrencia["id"], "registroMacroscopiaId": gravado["id"], "texto": laudo,
            "autor": responsavel, "registradoEm": agora,
        }, motivo_nova_execucao="Nova macroscopia após revisão da peça")
        if await self.etapas.concluir_ocorrencia(ocorrencia["id"], responsavel, agora) is None:
            raise HTTPException(status_code=409, detail=f"A macroscopia do caso {numero} já foi concluída por outro usuário.")
        proxima = await self.etapas.abrir_ocorrencia(numero, destino)

        status_anterior, etapa_anterior = caso["status"], caso.get("etapaAtual")
        caso.update({"status": STATUS_CASO_POR_ETAPA[destino], "etapaAtual": destino, "etapaAtualDesde": agora})
        await self.casos.salvar_caso(caso)
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "MACROSCOPIA_CONCLUIDA", "Macroscopia concluída",
            f"Laudo da macroscopia registrado ({len(dados['descricoesAmostras'])} amostra{'s' if len(dados['descricoesAmostras']) != 1 else ''}, "
            f"{len(cassetes)} cassete{'s' if len(cassetes) != 1 else ''}). "
            f"Encaminhado para {ETAPAS[destino]}.",
            setor=SETOR_MACROSCOPIA, ocorrido_em=agora,
        ))
        await _auditar(
            self.session, usuario, ip, "MACROSCOPIA_CONCLUIDA", f"caso_ap:{numero}",
            {"status": status_anterior, "etapaAtual": etapa_anterior, "registro": anterior},
            {"status": caso["status"], "etapaAtual": destino, "registro": gravado, "laudo": laudo, "proximaOcorrencia": proxima},
        )
        return await self.obter_registro(numero)


    # --- Clivagem em cassetes (M5, change add-macroscopy-grossing-materials) ---------------

    async def _cassetes(self, numero: str) -> list[dict[str, Any]]:
        cassetes = await self._exigir_registros().listar_cassetes(numero)
        return sorted(cassetes, key=lambda item: ordem_rotulo(item["rotulo"]))

    @staticmethod
    def _campos_cassete(entrada: dict[str, Any]) -> dict[str, Any]:
        """Valida fragmentos (1 a 10 ou “Vários”) e colorações do catálogo; a H&E é implícita."""
        quantidade, varios = entrada.get("quantidadeFragmentos"), bool(entrada.get("fragmentosVarios"))
        if quantidade and varios:
            raise HTTPException(status_code=422, detail="Informe a quantidade de fragmentos (1 a 10) ou “Vários”, não os dois.")
        coloracoes: list[str] = []
        for bruto in entrada.get("coloracoesEspeciais") or []:
            codigo = str(bruto).strip().upper()
            if codigo == COLORACAO_IMPLICITA:
                raise HTTPException(status_code=422, detail="A H&E é feita em todo cassete e não precisa ser marcada.")
            if codigo not in NOMES_COLORACOES:
                raise HTTPException(status_code=422, detail=f"A coloração {bruto} não está no catálogo.")
            if codigo not in coloracoes:
                coloracoes.append(codigo)
        return {
            "quantidadeFragmentos": None if varios else quantidade,
            "fragmentosVarios": varios,
            "descricao": (entrada.get("descricao") or "").strip() or None,
            "coloracoesEspeciais": coloracoes,
        }

    @staticmethod
    def _validar_rotulo(
        bruto: str, codigo_amostra: str, cassetes: list[dict[str, Any]], codigo_atual: str | None = None
    ) -> str:
        """Rótulo único no caso; a letra pertence a uma só amostra; `B` e `B1` não convivem."""
        rotulo = normalizar_rotulo(bruto)
        if not ROTULO_CASSETE.match(rotulo):
            raise HTTPException(
                status_code=422,
                detail="Rótulo de cassete inválido: use a letra (A, B…) e, para subdividir, um número (B1, B2…).",
            )
        outros = [item for item in cassetes if item["codigo"] != codigo_atual]
        if any(item["rotulo"] == rotulo for item in outros):
            raise HTTPException(status_code=422, detail=f"O rótulo {rotulo} já existe neste caso.")
        base = base_do_rotulo(rotulo)
        mesma_letra = [item for item in outros if base_do_rotulo(item["rotulo"]) == base]
        if any(item["codigoAmostra"] != codigo_amostra for item in mesma_letra):
            raise HTTPException(status_code=422, detail=f"A letra {base} já está em cassete de outra amostra.")
        if rotulo == base and mesma_letra:
            raise HTTPException(status_code=422, detail=f"O cassete {base} está subdividido; use {base}1, {base}2…")
        if rotulo != base and any(item["rotulo"] == base for item in mesma_letra):
            raise HTTPException(status_code=422, detail=f"Renomeie o cassete {base} para {base}1 antes de criar outra subdivisão.")
        return rotulo

    async def _clivagem_editavel(self, numero: str) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
        """Clivagem só muda com a Macroscopia em andamento; depois da conclusão, 409."""
        caso = await self._caso_existente(numero)
        ocorrencia = await self._ocorrencia_editavel(caso)
        return caso, ocorrencia, await self._cassetes(caso["numeroInterno"])

    @staticmethod
    def _cassete_da_ocorrencia(
        codigo: str, cassetes: list[dict[str, Any]], ocorrencia: dict[str, Any], numero: str
    ) -> dict[str, Any]:
        cassete = next((item for item in cassetes if item["codigo"] == codigo.strip().upper()), None)
        if cassete is None:
            raise HTTPException(status_code=404, detail=f"Cassete {codigo} não encontrado no caso {numero}.")
        if cassete.get("ocorrenciaMacroscopiaId") != ocorrencia["id"]:
            raise HTTPException(
                status_code=409,
                detail=f"O cassete {cassete['rotulo']} é de uma macroscopia já concluída e não pode ser alterado.",
            )
        return cassete

    async def criar_cassete(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Cria o cassete sob a amostra, com a próxima letra do caso quando o rótulo não vem."""
        return await self._com_codigo_unico(lambda: self._criar_cassete(entrada, usuario, ip))

    async def _criar_cassete(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        caso, ocorrencia, cassetes = await self._clivagem_editavel(entrada["numeroInterno"])
        numero = caso["numeroInterno"]
        codigo_amostra = entrada["codigoAmostra"].strip().upper()
        amostra = next((item for item in amostras_do_caso(caso) if item["codigoAmostra"] == codigo_amostra), None)
        if amostra is None:
            raise HTTPException(status_code=422, detail=f"A amostra {codigo_amostra} não pertence a este caso.")
        rotulo = self._validar_rotulo(entrada.get("rotulo") or proximo_rotulo(cassetes), codigo_amostra, cassetes)
        campos = self._campos_cassete(entrada)
        if campos["descricao"] is None and not any(item["codigoAmostra"] == codigo_amostra for item in cassetes):
            campos["descricao"] = amostra["descricaoMaterial"] or None  # 1º cassete herda a descrição da amostra
        registros = self._exigir_registros()
        criado = await registros.criar_cassete(numero, await registros.proximo_codigo_cassete(numero), codigo_amostra, {
            "tipoItem": "BLOCO",
            "rotulo": rotulo,
            **campos,
            "origem": "ROTINA",
            "status": "DISPONIVEL",
            "ocorrenciaMacroscopiaId": ocorrencia["id"],
            "criadoPor": responsavel_autenticado(usuario),
            "criadoEm": agora_iso(),
        })
        await _auditar(self.session, usuario, ip, "MACROSCOPIA_CASSETE_CRIADO", f"item_material:{criado['codigo']}", None, criado)
        return {"cassetes": await self._cassetes(numero)}

    async def alterar_cassete(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Altera rótulo (subdivisão ou correção), fragmentos, descrição e colorações."""
        caso, ocorrencia, cassetes = await self._clivagem_editavel(entrada["numeroInterno"])
        numero = caso["numeroInterno"]
        anterior = self._cassete_da_ocorrencia(entrada["codigo"], cassetes, ocorrencia, numero)
        rotulo = self._validar_rotulo(entrada["rotulo"], anterior["codigoAmostra"], cassetes, anterior["codigo"])
        dados = {chave: valor for chave, valor in anterior.items() if chave not in ("codigo", "codigoAmostra")}
        dados.update({
            "rotulo": rotulo,
            **self._campos_cassete(entrada),
            "atualizadoPor": responsavel_autenticado(usuario),
            "atualizadoEm": agora_iso(),
        })
        gravado = await self._exigir_registros().atualizar_cassete(anterior["codigo"], dados)
        await _auditar(self.session, usuario, ip, "MACROSCOPIA_CASSETE_ALTERADO", f"item_material:{anterior['codigo']}", anterior, gravado)
        return {"cassetes": await self._cassetes(numero)}

    async def remover_cassete(self, numero: str, codigo: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Remoção lógica antes da conclusão (sem DELETE físico, 06-arquitetura.md)."""
        caso, ocorrencia, cassetes = await self._clivagem_editavel(numero)
        anterior = self._cassete_da_ocorrencia(codigo, cassetes, ocorrencia, caso["numeroInterno"])
        dados = {chave: valor for chave, valor in anterior.items() if chave not in ("codigo", "codigoAmostra")}
        dados.update({"removidoPor": responsavel_autenticado(usuario), "removidoEm": agora_iso()})
        gravado = await self._exigir_registros().atualizar_cassete(anterior["codigo"], dados)
        await _auditar(self.session, usuario, ip, "MACROSCOPIA_CASSETE_REMOVIDO", f"item_material:{anterior['codigo']}", anterior, gravado)
        return {"cassetes": await self._cassetes(caso["numeroInterno"])}

    async def _descartar_cassetes_da_ocorrencia(
        self, numero: str, ocorrencia: dict[str, Any], usuario: dict[str, Any], ip: str | None, agora: str
    ) -> list[str]:
        """Remoção lógica dos cassetes da ocorrência devolvida (sem DELETE físico, 06-arquitetura.md)."""
        registros, responsavel, rotulos = self._exigir_registros(), responsavel_autenticado(usuario), []
        for anterior in await self._cassetes(numero):
            if anterior.get("ocorrenciaMacroscopiaId") != ocorrencia["id"]:
                continue
            dados = {chave: valor for chave, valor in anterior.items() if chave not in ("codigo", "codigoAmostra")}
            dados.update({"removidoPor": responsavel, "removidoEm": agora, "motivoRemocao": "DEVOLVIDA_RECEPCAO"})
            gravado = await registros.atualizar_cassete(anterior["codigo"], dados)
            await _auditar(self.session, usuario, ip, "MACROSCOPIA_CASSETE_REMOVIDO", f"item_material:{anterior['codigo']}", anterior, gravado)
            rotulos.append(anterior["rotulo"])
        return rotulos

    async def um_cassete_por_amostra(self, numero: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Atalho: um cassete para cada amostra que ainda não tem, com letras em sequência."""
        return await self._com_codigo_unico(lambda: self._um_cassete_por_amostra(numero, usuario, ip))

    async def _um_cassete_por_amostra(self, numero: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        caso, ocorrencia, cassetes = await self._clivagem_editavel(numero)
        numero = caso["numeroInterno"]
        registros = self._exigir_registros()
        responsavel, agora = responsavel_autenticado(usuario), agora_iso()
        criados: list[dict[str, Any]] = []
        for amostra in amostras_do_caso(caso):
            if any(item["codigoAmostra"] == amostra["codigoAmostra"] for item in cassetes):
                continue
            criado = await registros.criar_cassete(numero, await registros.proximo_codigo_cassete(numero), amostra["codigoAmostra"], {
                "tipoItem": "BLOCO",
                "rotulo": proximo_rotulo(cassetes),
                "quantidadeFragmentos": None,
                "fragmentosVarios": False,
                "descricao": amostra["descricaoMaterial"] or None,
                "coloracoesEspeciais": [],
                "origem": "ROTINA",
                "status": "DISPONIVEL",
                "ocorrenciaMacroscopiaId": ocorrencia["id"],
                "criadoPor": responsavel,
                "criadoEm": agora,
            })
            cassetes.append(criado)
            criados.append(criado)
        if criados:
            await _auditar(self.session, usuario, ip, "MACROSCOPIA_CASSETES_POR_AMOSTRA", f"caso_ap:{numero}", None, {"cassetes": criados})
        return {"cassetes": await self._cassetes(numero), "criados": len(criados)}

    # --- Não conformidade e retornos (M6, change add-macroscopy-return-flow) ---------------

    async def registrar_nao_conformidade(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Não conformidade na bancada com os dois desfechos do AGHU (18/11).

        Se a macro ainda não salvou no AGHU, o caso é devolvido à Recepção com a mesma
        solicitação; se já salvou, o exame é cancelado e a Recepção abre nova solicitação.
        Nos dois casos a ocorrência fica DISPENSADA e o rascunho ou registro é preservado.
        Na devolução, a amostra que volta é nova (decisão de 08/12): os cassetes desta
        ocorrência são removidos logicamente, e a nova macroscopia recomeça na letra A.
        """
        caso = await self._caso_existente(entrada["numeroInterno"])
        numero = caso["numeroInterno"]
        if caso["status"] in STATUS_CASO_BLOQUEADOS:
            rotulo = STATUS_CASO_BLOQUEADOS[caso["status"]]
            raise HTTPException(status_code=409, detail=f'O caso {numero} está "{rotulo}" e não aceita não conformidade.')
        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(numero, ETAPA)
        if ocorrencia is None:
            raise HTTPException(status_code=409, detail=f"O caso {numero} não está na Macroscopia.")
        tipo = entrada["tipo"]
        if tipo not in MOTIVOS_NC_BANCADA:
            raise HTTPException(status_code=422, detail="Motivo de não conformidade não disponível na bancada.")
        descricao = (entrada.get("descricao") or "").strip()
        if tipo == "OUTROS" and not descricao:
            raise HTTPException(status_code=422, detail="Descreva a não conformidade no motivo “Outros”.")
        descricao = descricao or TIPOS_NAO_CONFORMIDADE[tipo]
        cancelar = bool(entrada["macroSalvaNoAghu"])
        if not cancelar and _laudo_vigente(await self._exigir_registros().listar_laudos(numero)):
            # Revisão da peça: a macro deste caso já foi concluída e registrada (D1), então a regra
            # de 18/11 só admite cancelar o exame; devolver a mesma solicitação não é possível.
            raise HTTPException(
                status_code=422,
                detail="A macroscopia deste caso já foi concluída antes: a não conformidade só pode cancelar o exame.",
            )
        desfecho = "CANCELAR_EXAME" if cancelar else "DEVOLVER_RECEPCAO"

        agora = agora_iso()
        responsavel = responsavel_autenticado(usuario)
        codigo_retorno = "EXAME_CANCELADO" if cancelar else "DEVOLVIDA_RECEPCAO"
        dispensada = await self.etapas.dispensar_ocorrencia(
            ocorrencia["id"], responsavel, agora, observacao_retorno(codigo_retorno, f"{TIPOS_NAO_CONFORMIDADE[tipo]} — {descricao}"),
        )
        if dispensada is None:
            raise HTTPException(status_code=409, detail=f"A macroscopia do caso {numero} já foi encerrada por outro usuário.")

        solicitacao = caso["solicitacao"]
        status_anterior = caso["status"]
        nao_conformidade = await self.casos.adicionar_nao_conformidade({
            "casoNumero": numero,
            "solicitacaoCodigo": solicitacao["codigoSolicitacao"],
            "solicitacaoIds": [solicitacao["id"]],
            "tipo": tipo,
            "descricao": descricao,
            "observacao": (entrada.get("observacao") or "").strip() or None,
            "setor": SETOR_MACROSCOPIA,
            "etapa": SETOR_MACROSCOPIA,
            "etapaCodigo": ETAPA,
            "unidadeOrigem": solicitacao.get("unidade"),
            "registradoPor": responsavel,
            "registradoEm": agora,
            "status": "RESOLVIDA" if cancelar else "ABERTA",
            # Ao regularizar, o caso volta a aguardar a chegada na Macroscopia (nova ocorrência).
            "statusCasoAnterior": "RECEBIDO",
            "desfecho": desfecho,
            "macroSalvaNoAghu": cancelar,
        })
        devolucao, cassetes_descartados = None, []
        if cancelar:
            caso["status"] = "CANCELADO"
            caso["cancelamento"] = {
                "motivo": f"Não conformidade na Macroscopia: {descricao}. Abrir nova solicitação no AGHU.",
                "canceladoPor": responsavel,
                "canceladoEm": agora,
            }
        else:
            devolucao = await self.casos.adicionar_devolucao({
                "naoConformidadeId": nao_conformidade["id"],
                "casoNumero": numero,
                "solicitacaoCodigo": solicitacao["codigoSolicitacao"],
                "solicitacaoIds": [solicitacao["id"]],
                "unidadeOrigem": solicitacao.get("unidade"),
                "devolvidoPor": responsavel,
                "novaAmostraSolicitada": True,
                "situacao": "AGUARDANDO_NOVA_AMOSTRA",
                "devolvidaEm": agora,
                "statusCasoAnterior": "RECEBIDO",
                "rejeicaoNaRecepcao": False,
            })
            caso["status"] = "DEVOLVIDO"
            cassetes_descartados = await self._descartar_cassetes_da_ocorrencia(numero, ocorrencia, usuario, ip, agora)
        await self.casos.salvar_caso(caso)
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "NAO_CONFORMIDADE", "Não conformidade registrada",
            f"{TIPOS_NAO_CONFORMIDADE[tipo]} — {descricao} (identificada na Macroscopia).",
            setor=SETOR_MACROSCOPIA, ocorrido_em=agora,
        ))
        if cancelar:
            await self.casos.adicionar_historico(numero, _evento_historico(
                responsavel, "CASO_CANCELADO", "Exame cancelado",
                "A macro já havia salvo no AGHU: o exame foi cancelado e a Recepção deve abrir nova solicitação.",
                setor=SETOR_MACROSCOPIA, ocorrido_em=agora,
            ))
        else:
            await self.casos.adicionar_historico(numero, _evento_historico(
                responsavel, "DEVOLUCAO", "Devolvido à Recepção",
                "A macro ainda não havia salvo no AGHU: a Recepção cancela o recebimento e regulariza com a mesma solicitação."
                + (f" Cassetes descartados: {', '.join(cassetes_descartados)}." if cassetes_descartados else ""),
                setor=SETOR_MACROSCOPIA, ocorrido_em=agora,
            ))
        await _auditar(
            self.session, usuario, ip, "MACROSCOPIA_NAO_CONFORMIDADE", f"caso_ap:{numero}",
            {"status": status_anterior, "ocorrencia": ocorrencia},
            {
                "status": caso["status"], "ocorrencia": dispensada, "desfecho": desfecho, "macroSalvaNoAghu": cancelar,
                "naoConformidade": nao_conformidade["id"], "devolucao": devolucao["id"] if devolucao else None,
            },
        )
        return {
            "desfecho": desfecho,
            "naoConformidade": nao_conformidade,
            "devolucao": devolucao,
            "caso": await self.casos.buscar_caso(numero) or caso,
        }

    async def solicitar_revisao_peca(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Retorno técnico da Microscopia (HC4): nova ocorrência de Macroscopia, sem alterar o registro anterior."""
        caso = await self._caso_existente(entrada["numeroInterno"])
        numero = caso["numeroInterno"]
        motivo = (entrada.get("motivo") or "").strip()
        if not motivo:
            raise HTTPException(status_code=422, detail="Informe o motivo da revisão da peça.")
        if caso["status"] in STATUS_CASO_BLOQUEADOS:
            rotulo = STATUS_CASO_BLOQUEADOS[caso["status"]]
            raise HTTPException(status_code=409, detail=f'O caso {numero} está "{rotulo}" e não aceita retorno.')
        if caso["tipoExame"] != "HP" or not await self._exigir_registros().buscar_ultimo_concluido(numero):
            raise HTTPException(status_code=409, detail=f"O caso {numero} não tem macroscopia concluída para revisar.")
        microscopia = await self.etapas.buscar_ocorrencia_ativa(numero, "MICROSCOPIA")
        if microscopia is None:
            raise HTTPException(status_code=409, detail=f"O caso {numero} não está na Microscopia.")

        agora = agora_iso()
        responsavel = responsavel_autenticado(usuario)
        dispensada = await self.etapas.dispensar_ocorrencia(
            microscopia["id"], responsavel, agora, observacao_retorno("RETORNO_MACROSCOPIA", motivo),
        )
        if dispensada is None:
            raise HTTPException(status_code=409, detail=f"A microscopia do caso {numero} já foi encerrada por outro usuário.")
        nova = await self.etapas.abrir_ocorrencia(
            numero, ETAPA, observacao_retorno("REVISAO_PECA", f"{motivo} (solicitada por {responsavel['nome']})"),
        )
        status_anterior, etapa_anterior = caso["status"], caso.get("etapaAtual")
        caso.update({"status": STATUS_CASO_POR_ETAPA[ETAPA], "etapaAtual": ETAPA, "etapaAtualDesde": agora})
        await self.casos.salvar_caso(caso)
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "RETORNO_ETAPA", "Retorno para revisão da peça",
            f"{motivo}. O caso volta à fila da Macroscopia; o registro anterior é mantido.",
            setor="Microscopia", ocorrido_em=agora,
        ))
        await _auditar(
            self.session, usuario, ip, "MACROSCOPIA_REVISAO_PECA", f"caso_ap:{numero}",
            {"status": status_anterior, "etapaAtual": etapa_anterior, "ocorrencia": microscopia},
            {"status": caso["status"], "etapaAtual": ETAPA, "ocorrencia": dispensada, "novaOcorrencia": nova},
        )
        return {"ocorrencia": nova, "caso": await self.casos.buscar_caso(numero) or caso}

    # --- Laudo macroscópico versionado (M7, change add-macroscopy-report) -----------------

    async def _registrar_laudo(
        self, numero: str, dados: dict[str, Any], motivo_nova_execucao: str | None = None
    ) -> dict[str, Any]:
        """Grava a versão 1 ou, se já houver laudo (revisão da peça), uma nova versão ligada à vigente."""
        registros = self._exigir_registros()
        vigente = _laudo_vigente(await registros.listar_laudos(numero))
        if vigente is not None and not dados.get("motivoCorrecao"):
            dados = {**dados, "motivoCorrecao": motivo_nova_execucao}
        versao = await registros.registrar_versao_laudo(numero, dados, vigente["id"] if vigente else None)
        if versao is None:
            raise HTTPException(status_code=409, detail=f"O laudo do caso {numero} foi alterado por outro usuário. Recarregue a página.")
        return versao

    async def corrigir_laudo(self, entrada: dict[str, Any], usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Correção do texto (residente, staff ou técnico, 04/12): nova versão com motivo; a anterior fica SUBSTITUIDO."""
        caso = await self._caso_existente(entrada["numeroInterno"])
        numero = caso["numeroInterno"]
        if caso["status"] in STATUS_CASO_BLOQUEADOS:
            rotulo = STATUS_CASO_BLOQUEADOS[caso["status"]]
            raise HTTPException(status_code=409, detail=f'O caso {numero} está "{rotulo}" e não aceita correção do laudo.')
        texto = (entrada.get("texto") or "").strip()
        motivo = (entrada.get("motivo") or "").strip()
        if not motivo:
            raise HTTPException(status_code=422, detail="Informe o motivo da correção.")
        if not texto:
            raise HTTPException(status_code=422, detail="O texto do laudo não pode ficar vazio.")
        vigente = _laudo_vigente(await self._exigir_registros().listar_laudos(numero))
        if vigente is None:
            raise HTTPException(status_code=409, detail=f"O caso {numero} ainda não tem laudo macroscópico.")
        if vigente["versao"] != entrada["versaoVigente"]:
            raise HTTPException(
                status_code=409,
                detail=f"O laudo do caso {numero} já está na versão {vigente['versao']}. Recarregue a página antes de corrigir.",
            )
        if texto == vigente["texto"].strip():
            raise HTTPException(status_code=422, detail="O texto corrigido é igual ao da versão vigente.")
        if tem_lacuna_pendente(texto):
            # Mesma regra da conclusão (add-macroscopy-text-masks): laudo não sai com lacuna vazia.
            raise HTTPException(status_code=422, detail="Preencha as lacunas da máscara no texto do laudo.")

        agora = agora_iso()
        responsavel = responsavel_autenticado(usuario)
        nova = await self._registrar_laudo(numero, {
            "casoEtapaId": vigente["casoEtapaId"], "registroMacroscopiaId": vigente["registroMacroscopiaId"],
            "texto": texto, "autor": responsavel, "registradoEm": agora, "motivoCorrecao": motivo,
        })
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "LAUDO_MACROSCOPICO_CORRIGIDO", "Laudo macroscópico corrigido",
            f"Versão {nova['versao']} (substitui a versão {vigente['versao']}). Motivo: {motivo}",
            setor=SETOR_MACROSCOPIA, ocorrido_em=agora,
        ))
        await _auditar(
            self.session, usuario, ip, "MACROSCOPIA_LAUDO_CORRIGIDO", f"caso_ap:{numero}",
            {"laudo": vigente}, {"laudo": nova},
        )
        return {"vigente": nova, "versoes": await self._exigir_registros().listar_laudos(numero)}

