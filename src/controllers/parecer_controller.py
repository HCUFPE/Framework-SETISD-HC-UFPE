"""Parecer preliminar do residente e revisão do patologista (fluxo HP, add-microscopy-opinion-review).

Transições (todas validadas aqui, 409 para estado errado):
- rascunho: livre enquanto o caso está na Microscopia (D-001);
- envio: texto obrigatório; conclui MICROSCOPIA e abre APROVACAO (AGUARDANDO_APROVACAO);
- devolução: motivo obrigatório; conclui APROVACAO e reabre MICROSCOPIA (D-003). Nunca usa o
  status de caso DEVOLVIDO, que é devolução de material;
- aprovação: conclui APROVACAO, abre ARQUIVO e conclui o caso como LAUDO_CONCLUIDO (D-008, provisória).

Ordem de escrita (como em `ProcessamentoController.concluir`): primeiro as atualizações
condicionais (parecer e ocorrência), que detectam ações concorrentes; depois caso e histórico;
por último a auditoria, que confirma a transação. Uma falha antes dela não deixa nada gravado.
"""

from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.fluxo_helper import STATUS_CASO_POR_ETAPA, proxima_etapa
from ..providers.interfaces.caso_etapa_provider_interface import CasoEtapaProviderInterface
from ..providers.interfaces.parecer_provider_interface import ParecerProviderInterface
from ..providers.interfaces.reception_provider_interface import ReceptionProviderInterface
from .reception_controller import ETAPAS, _auditar, _evento_historico, agora_iso, normalizar_codigo, responsavel_autenticado

TIPO_EXAME = "HP"
ETAPA_MICROSCOPIA = "MICROSCOPIA"
ETAPA_APROVACAO = "APROVACAO"
STATUS_EM_MICROSCOPIA = STATUS_CASO_POR_ETAPA[ETAPA_MICROSCOPIA]
STATUS_AGUARDANDO_APROVACAO = STATUS_CASO_POR_ETAPA[ETAPA_APROVACAO]
# D-008: a aprovação conclui o caso. Explícito: STATUS_CASO_POR_ETAPA["ARQUIVO"] daria EM_ARQUIVAMENTO.
STATUS_LAUDO_CONCLUIDO = "LAUDO_CONCLUIDO"
SETOR_MICROSCOPIA = "Microscopia"
OBSERVACAO_DEVOLUCAO = "Parecer devolvido para ajustes"


def _texto_preenchido(texto: str | None) -> bool:
    """Texto vazio ou só com espaços não conta como preenchido (D-001)."""
    return bool(texto and texto.strip())


class ParecerController:
    """Rascunho, envio, devolução e aprovação do parecer preliminar."""

    def __init__(
        self,
        casos: ReceptionProviderInterface,
        etapas: CasoEtapaProviderInterface,
        pareceres: ParecerProviderInterface,
        session: AsyncSession,
    ):
        """Providers na mesma sessão da auditoria: uma transação por requisição."""
        self.casos = casos
        self.etapas = etapas
        self.pareceres = pareceres
        self.session = session

    # --- leitura e validações ------------------------------------------------------------

    async def _caso(self, numero: str) -> dict[str, Any]:
        """Carrega o caso ou responde 404."""
        caso = await self.casos.buscar_caso(normalizar_codigo(numero))
        if caso is None:
            raise HTTPException(status_code=404, detail=f"Caso {normalizar_codigo(numero)} não encontrado.")
        return caso

    async def _ocorrencia_ativa(self, caso: dict[str, Any], status: str, etapa: str, acao: str) -> dict[str, Any]:
        """Exige caso HP no status e na etapa esperados, com ocorrência ativa da etapa (409 se não)."""
        numero = caso["numeroInterno"]
        if caso.get("tipoExame") != TIPO_EXAME:
            raise HTTPException(status_code=409, detail=f"O parecer preliminar só se aplica a casos HP; {numero} é {caso.get('tipoExame')}.")
        if caso.get("status") != status or caso.get("etapaAtual") != etapa:
            raise HTTPException(
                status_code=409,
                detail=f"Não é possível {acao}: o caso {numero} está {caso.get('status')} "
                f"(etapa {caso.get('etapaAtual')}), e a ação exige {status} na etapa {ETAPAS[etapa]}.",
            )
        ocorrencia = await self.etapas.buscar_ocorrencia_ativa(numero, etapa)
        if ocorrencia is None:
            raise HTTPException(status_code=409, detail=f"O caso {numero} não tem etapa de {ETAPAS[etapa]} em aberto.")
        return ocorrencia

    async def _versao_atual(self, numero: str) -> dict[str, Any] | None:
        """A maior versão do parecer do caso, ou None."""
        versoes = await self.pareceres.listar_versoes(numero)
        return versoes[-1] if versoes else None

    async def _resposta(self, numero: str) -> dict[str, Any]:
        """Caso (só número, tipo, status e etapa), versão atual e histórico de versões."""
        caso = await self._caso(numero)
        versoes = await self.pareceres.listar_versoes(caso["numeroInterno"])
        return {
            "caso": {chave: caso.get(chave) for chave in ("numeroInterno", "tipoExame", "status", "etapaAtual", "etapaAtualDesde")},
            "atual": versoes[-1] if versoes else None,
            "versoes": versoes,
        }

    async def obter(self, numero: str) -> dict[str, Any]:
        """Parecer atual do caso (rascunho recuperável) e suas versões."""
        return await self._resposta(numero)

    async def _iniciar_se_pendente(self, ocorrencia: dict[str, Any], responsavel: dict[str, str], agora: str) -> dict[str, Any]:
        """Ocorrências abertas nascem PENDENTE; inicia antes de concluir (sem chegada na etapa, D-005)."""
        if ocorrencia["status"] != "PENDENTE":
            return ocorrencia
        iniciada = await self.etapas.iniciar_ocorrencia(ocorrencia["id"], responsavel, agora)
        if iniciada is None:
            raise HTTPException(status_code=409, detail="A etapa foi alterada por outra operação. Recarregue o caso.")
        return iniciada

    async def _concluir(self, ocorrencia: dict[str, Any], responsavel: dict[str, str], agora: str, mensagem: str) -> None:
        """Inicia se preciso e conclui a ocorrência; 409 se outra ação já a concluiu."""
        ocorrencia = await self._iniciar_se_pendente(ocorrencia, responsavel, agora)
        if await self.etapas.concluir_ocorrencia(ocorrencia["id"], responsavel, agora) is None:
            raise HTTPException(status_code=409, detail=mensagem)

    # --- residente ---------------------------------------------------------------------------

    async def _gravar_rascunho(
        self, caso: dict[str, Any], ocorrencia: dict[str, Any], texto: str, responsavel: dict[str, str], agora: str
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """Cria ou atualiza o rascunho; retorna (versão anterior, versão gravada)."""
        numero = caso["numeroInterno"]
        atual = await self._versao_atual(numero)
        if atual is not None and atual["status"] in ("EM_REVISAO", "APROVADO"):
            raise HTTPException(status_code=409, detail=f"O parecer do caso {numero} já foi enviado e não pode ser editado.")
        if atual is None or atual["status"] == "DEVOLVIDO":
            # Após devolução, a correção é nova versão; a devolvida fica preservada (D-003).
            gravada = await self.pareceres.criar_versao(numero, texto, responsavel, agora, ocorrencia["id"], atual)
            return atual, gravada
        gravada = await self.pareceres.atualizar_rascunho(atual["id"], texto, responsavel, agora)
        if gravada is None:
            raise HTTPException(status_code=409, detail=f"O parecer do caso {numero} foi alterado por outra operação.")
        return atual, gravada

    async def salvar_rascunho(self, numero: str, texto: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Salva rascunho, mesmo vazio ou incompleto; o primeiro rascunho inicia a etapa de Microscopia."""
        caso = await self._caso(numero)
        numero = caso["numeroInterno"]
        ocorrencia = await self._ocorrencia_ativa(caso, STATUS_EM_MICROSCOPIA, ETAPA_MICROSCOPIA, "salvar o parecer")
        agora, responsavel = agora_iso(), responsavel_autenticado(usuario)
        anterior, gravada = await self._gravar_rascunho(caso, ocorrencia, texto, responsavel, agora)
        await self._iniciar_se_pendente(ocorrencia, responsavel, agora)
        await _auditar(self.session, usuario, ip, "PARECER_RASCUNHO_SALVO", f"caso_ap:{numero}",
                       anterior if anterior and anterior["id"] == gravada["id"] else None, gravada)
        return await self._resposta(numero)

    async def enviar(self, numero: str, texto: str | None, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Envia o parecer completo à revisão: conclui a Microscopia e abre a Aprovação."""
        caso = await self._caso(numero)
        numero = caso["numeroInterno"]
        ocorrencia = await self._ocorrencia_ativa(caso, STATUS_EM_MICROSCOPIA, ETAPA_MICROSCOPIA, "enviar o parecer")
        agora, responsavel = agora_iso(), responsavel_autenticado(usuario)

        atual = await self._versao_atual(numero)
        if texto is not None:
            _, atual = await self._gravar_rascunho(caso, ocorrencia, texto, responsavel, agora)
        if atual is None or atual["status"] != "RASCUNHO":
            raise HTTPException(status_code=422, detail="Escreva o parecer preliminar antes de enviá-lo para revisão.")
        if not _texto_preenchido(atual["texto"]):
            raise HTTPException(status_code=422, detail="O parecer preliminar está vazio. Preencha o texto antes de enviar.")

        enviada = await self.pareceres.mudar_status(
            atual["id"], "RASCUNHO", "EM_REVISAO", {"autor": responsavel, "registradoEm": agora}
        )
        if enviada is None:
            raise HTTPException(status_code=409, detail=f"O parecer do caso {numero} já foi enviado por outro usuário.")
        substituida = None
        if atual.get("versaoAnteriorId"):
            substituida = await self.pareceres.mudar_status(atual["versaoAnteriorId"], "DEVOLVIDO", "SUBSTITUIDO")
        await self._concluir(ocorrencia, responsavel, agora, f"O parecer do caso {numero} já foi enviado por outro usuário.")
        destino = proxima_etapa(caso["tipoExame"], ETAPA_MICROSCOPIA)
        proxima = await self.etapas.abrir_ocorrencia(numero, destino)

        status_anterior, etapa_anterior = caso["status"], caso.get("etapaAtual")
        caso.update({"status": STATUS_CASO_POR_ETAPA[destino], "etapaAtual": destino, "etapaAtualDesde": agora})
        await self.casos.salvar_caso(caso)
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "PARECER_ENVIADO", "Parecer preliminar enviado para revisão",
            f"Versão {enviada['versao']}. Encaminhado para {ETAPAS[destino]}.",
            setor=SETOR_MICROSCOPIA, ocorrido_em=agora,
        ))
        await _auditar(
            self.session, usuario, ip, "PARECER_ENVIADO", f"caso_ap:{numero}",
            {"status": status_anterior, "etapaAtual": etapa_anterior, "parecer": atual},
            {"status": caso["status"], "etapaAtual": destino, "parecer": enviada,
             "parecerSubstituido": substituida, "proximaOcorrencia": proxima},
        )
        return await self._resposta(numero)

    # --- patologista -------------------------------------------------------------------------

    async def _em_revisao(self, numero: str, acao: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        """Caso aguardando aprovação, ocorrência APROVACAO ativa e versão EM_REVISAO."""
        caso = await self._caso(numero)
        ocorrencia = await self._ocorrencia_ativa(caso, STATUS_AGUARDANDO_APROVACAO, ETAPA_APROVACAO, acao)
        atual = await self._versao_atual(caso["numeroInterno"])
        if atual is None or atual["status"] != "EM_REVISAO":
            raise HTTPException(status_code=409, detail=f"O caso {caso['numeroInterno']} não tem parecer aguardando revisão.")
        return caso, ocorrencia, atual

    async def devolver(self, numero: str, motivo: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Devolve o parecer ao residente com motivo; o caso volta à Microscopia (D-003)."""
        if not _texto_preenchido(motivo):
            raise HTTPException(status_code=422, detail="Informe o motivo da devolução do parecer.")
        caso, ocorrencia, atual = await self._em_revisao(numero, "devolver o parecer")
        numero = caso["numeroInterno"]
        agora, responsavel = agora_iso(), responsavel_autenticado(usuario)
        devolvida = await self.pareceres.mudar_status(atual["id"], "EM_REVISAO", "DEVOLVIDO", {
            "revisadoPor": responsavel, "revisadoEm": agora, "motivoDevolucao": motivo.strip(),
        })
        if devolvida is None:
            raise HTTPException(status_code=409, detail=f"O parecer do caso {numero} já foi revisado por outro usuário.")
        await self._concluir(ocorrencia, responsavel, agora, f"O parecer do caso {numero} já foi revisado por outro usuário.")
        reaberta = await self.etapas.abrir_ocorrencia(numero, ETAPA_MICROSCOPIA, OBSERVACAO_DEVOLUCAO)

        status_anterior = caso["status"]
        caso.update({"status": STATUS_EM_MICROSCOPIA, "etapaAtual": ETAPA_MICROSCOPIA, "etapaAtualDesde": agora})
        await self.casos.salvar_caso(caso)
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "PARECER_DEVOLVIDO", OBSERVACAO_DEVOLUCAO,
            f"Versão {devolvida['versao']}. Motivo: {motivo.strip()}", setor=SETOR_MICROSCOPIA, ocorrido_em=agora,
        ))
        await _auditar(
            self.session, usuario, ip, "PARECER_DEVOLVIDO", f"caso_ap:{numero}",
            {"status": status_anterior, "etapaAtual": ETAPA_APROVACAO, "parecer": atual},
            {"status": caso["status"], "etapaAtual": ETAPA_MICROSCOPIA, "parecer": devolvida, "proximaOcorrencia": reaberta},
        )
        return await self._resposta(numero)

    async def aprovar(self, numero: str, usuario: dict[str, Any], ip: str | None) -> dict[str, Any]:
        """Aprova o parecer, que passa a ser o laudo, e conclui o caso (D-008). Não libera no AGHU (D-006)."""
        caso, ocorrencia, atual = await self._em_revisao(numero, "aprovar o parecer")
        numero = caso["numeroInterno"]
        agora, responsavel = agora_iso(), responsavel_autenticado(usuario)
        aprovada = await self.pareceres.mudar_status(atual["id"], "EM_REVISAO", "APROVADO", {
            "revisadoPor": responsavel, "revisadoEm": agora,
        })
        if aprovada is None:
            raise HTTPException(status_code=409, detail=f"O parecer do caso {numero} já foi revisado por outro usuário.")
        await self._concluir(ocorrencia, responsavel, agora, f"O parecer do caso {numero} já foi revisado por outro usuário.")
        destino = proxima_etapa(caso["tipoExame"], ETAPA_APROVACAO)
        if destino is None:
            raise HTTPException(status_code=409, detail=f"O fluxo do exame {caso['tipoExame']} não tem etapa após a Aprovação.")
        proxima = await self.etapas.abrir_ocorrencia(numero, destino)

        status_anterior = caso["status"]
        caso.update({"status": STATUS_LAUDO_CONCLUIDO, "etapaAtual": destino, "etapaAtualDesde": agora})
        await self.casos.salvar_caso(caso)
        await self.casos.adicionar_historico(numero, _evento_historico(
            responsavel, "LAUDO_CONCLUIDO", "Laudo concluído",
            f"Parecer preliminar (versão {aprovada['versao']}) aprovado pelo patologista. Encaminhado para {ETAPAS[destino]}.",
            setor=SETOR_MICROSCOPIA, ocorrido_em=agora,
        ))
        await _auditar(
            self.session, usuario, ip, "LAUDO_CONCLUIDO", f"caso_ap:{numero}",
            {"status": status_anterior, "etapaAtual": ETAPA_APROVACAO, "parecer": atual},
            {"status": STATUS_LAUDO_CONCLUIDO, "etapaAtual": destino, "parecer": aprovada, "proximaOcorrencia": proxima},
        )
        return await self._resposta(numero)
